const api = require('../../utils/api.js');

Page({
  data: {
    ready: false,
    attemptId: 0,
    paper: {},
    questions: [],
    index: 0,
    q: {},
    answer: '',
    pickList: [],
    remaining: 0,
    clock: '00:00',
    answeredCount: 0,
    submitting: false,
    multiChecked: [],
    doneFlags: [],
    sheet: [],
    posText: '',
    qTypeText: '',
    prevDisabled: true,
    nextDisabled: false,
  },

  onLoad(q) {
    this.setData({ attemptId: Number(q.attempt_id || 0) });
    this.answers = {};
    this.load();
  },

  onUnload() { this.stopTimer(); },

  load() {
    api.request('/api/attempts/' + this.data.attemptId).then((res) => {
      if (res.attempt.status === 'submitted') {
        wx.redirectTo({ url: '/pages/result/result?attempt_id=' + this.data.attemptId });
        return;
      }
      const questions = res.questions || [];
      questions.forEach((q) => { this.answers[q.id] = q.saved_answer || ''; });
      this.setData({
        ready: true,
        paper: res.paper || {},
        questions: questions,
        remaining: res.remaining || 0,
      });
      this.showQuestion(0);
      this.startTimer();
    });
  },

  showQuestion(idx) {
    const q = this.data.questions[idx];
    if (!q) return;
    const answer = this.answers[q.id] || '';
    const opts = (q.options || []).slice().sort((a, b) => String(a.key).localeCompare(String(b.key)));
    const doneFlags = this.data.questions.map((x) => (this.answers[x.id] || '').trim() !== '');
    const sheet = this.data.questions.map((x, i) => ({
      idx: i,
      no: i + 1,
      done: doneFlags[i],
      cur: i === idx,
    }));
    const typeNames = { single: '单选', multiple: '多选', judge: '判断', fill: '填空', short: '简答' };
    this.setData({
      index: idx,
      q: q,
      answer: answer,
      posText: (idx + 1) + '/' + this.data.questions.length,
      prevDisabled: idx === 0,
      nextDisabled: idx === this.data.questions.length - 1,
      qTypeText: (typeNames[q.type] || '题目') + ' · ' + q.score + ' 分',
      doneFlags: doneFlags,
      sheet: sheet,
      pickList: opts.map((o) => Object.assign({}, o, {
        picked: q.type === 'multiple' ? answer.indexOf(o.key) >= 0 : answer === o.key,
      })),
      answeredCount: doneFlags.filter(Boolean).length,
    });
  },

  pick(e) {
    const key = e.currentTarget.dataset.key;
    const q = this.data.q;
    let answer = this.answers[q.id] || '';
    if (q.type === 'multiple') {
      const set = answer.split('').filter(Boolean);
      const i = set.indexOf(key);
      if (i >= 0) set.splice(i, 1); else set.push(key);
      answer = set.sort().join('');
    } else {
      answer = key;
    }
    this.save(q.id, answer);
    this.showQuestion(this.data.index);
  },

  onFill(e) {
    const q = this.data.q;
    this.setData({ answer: e.detail.value });
    this.save(q.id, e.detail.value, true);
  },

  save(questionId, answer, debounce) {
    this.answers[questionId] = answer;
    if (debounce) {
      clearTimeout(this.saveTimer);
      this.saveTimer = setTimeout(() => this.save(questionId, answer, false), 600);
      return;
    }
    api.request('/api/attempts/' + this.data.attemptId + '/answer', {
      method: 'POST',
      data: { question_id: questionId, answer: answer },
    }).catch(() => {});
  },

  prev() { if (this.data.index > 0) this.showQuestion(this.data.index - 1); },
  next() {
    if (this.data.index < this.data.questions.length - 1) this.showQuestion(this.data.index + 1);
  },
  jump(e) { this.showQuestion(Number(e.currentTarget.dataset.idx)); },

  startTimer() {
    this.stopTimer();
    this.tick();
    this.timer = setInterval(() => {
      if (this.data.remaining <= 0) {
        this.stopTimer();
        this.submit(true);
        return;
      }
      this.setData({ remaining: this.data.remaining - 1 });
      this.tick();
    }, 1000);
  },

  tick() {
    const s = Math.max(0, this.data.remaining);
    const mm = String(Math.floor(s / 60)).padStart(2, '0');
    const ss = String(s % 60).padStart(2, '0');
    this.setData({ clock: mm + ':' + ss });
  },

  stopTimer() { if (this.timer) { clearInterval(this.timer); this.timer = null; } },

  confirmSubmit() {
    const blank = this.data.questions.length - this.data.answeredCount;
    wx.showModal({
      title: '交卷确认',
      content: blank > 0 ? '还有 ' + blank + ' 题未作答，确定交卷吗？' : '确定交卷吗？交卷后不可修改。',
      success: (r) => { if (r.confirm) this.submit(false); },
    });
  },

  submit(auto) {
    if (this.data.submitting) return;
    this.setData({ submitting: true });
    this.stopTimer();
    api.request('/api/attempts/' + this.data.attemptId + '/submit', { method: 'POST' })
      .then(() => {
        wx.showToast({ title: auto ? '已自动交卷' : '交卷成功', icon: 'success' });
        setTimeout(() => {
          wx.redirectTo({ url: '/pages/result/result?attempt_id=' + this.data.attemptId });
        }, 600);
      })
      .catch(() => this.setData({ submitting: false }));
  },
});