const api = require('../../utils/api.js');

Page({
  data: {
    ready: false, attempt: {}, paper: {}, questions: [], wrongCount: 0, rate: 0,
    pass: false, practice: true, metricLabel: '', metricValue: '', minutesText: '0',
  },

  onLoad(q) {
    this.attemptId = Number(q.attempt_id || 0);
    this.load();
  },

  load() {
    api.request('/api/attempts/' + this.attemptId + '/result').then((res) => {
      const a = res.attempt || {};
      const p = res.paper || {};
      const total = Number(p.total_score || 0) || 1;
      const questions = (res.questions || []).map((q) => {
        const full = Number(q.got_score || 0) >= Number(q.full_score || 0) * 0.999;
        const opts = (q.options || []).slice().sort((x, y) => String(x.key).localeCompare(String(y.key)));
        return {
          id: q.id,
          seq: q.seq,
          stem: q.stem,
          type: q.type,
          got: q.got_score,
          fullScore: q.full_score,
          scoreText: (q.got_score || 0) + '/' + q.full_score + ' 分',
          correct: full,
          myAnswer: q.user_answer || '未作答',
          answerText: q.type === 'judge' ? (q.answer === 'T' ? '正确' : '错误') : q.answer,
          analysis: q.analysis,
          options: opts.map((o) => ({
            key: o.key,
            text: o.text,
            hit: (q.answer || '').indexOf(o.key) >= 0,
            mine: (q.user_answer || '').indexOf(o.key) >= 0,
          })),
        };
      });
      const practice = Number(p.pass_score || 0) <= 0;
      this.setData({
        ready: true,
        attempt: a,
        paper: p,
        questions: questions,
        wrongCount: res.wrong_count || 0,
        rate: Math.round((Number(a.score || 0) / total) * 1000) / 10,
        practice: practice,
        pass: Number(p.pass_score || 0) > 0 && Number(a.score || 0) >= Number(p.pass_score || 0),
        metricLabel: practice ? '题目数' : '及格线',
        metricValue: practice ? (questions.length + ' 题') : (p.pass_score + ' 分'),
        minutesText: String(a.time_used ? Math.round(a.time_used / 60) : 0),
      });
      wx.setNavigationBarTitle({ title: '成绩与解析' });
    });
  },

  again() {
    const cid = this.data.paper.course_id;
    if (!cid) return wx.switchTab({ url: '/pages/home/home' });
    wx.showLoading({ title: '组卷中' });
    api.request('/api/practice/start', { method: 'POST', data: { course_id: cid, count: 8 } })
      .then((res) => {
        wx.hideLoading();
        wx.redirectTo({ url: '/pages/quiz/quiz?attempt_id=' + res.attempt_id });
      }).catch(() => wx.hideLoading());
  },

  backHome() { wx.switchTab({ url: '/pages/home/home' }); },
});