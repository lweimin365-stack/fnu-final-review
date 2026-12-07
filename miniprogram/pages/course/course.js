const api = require('../../utils/api.js');

Page({
  data: {
    id: 0,
    course: null,
    stats: {},
    materials: [],
    chapters: [],
    examDate: '',
    minutes: 60,
    today: '',
    uploading: false,
  },

  onLoad(q) {
    const d = new Date();
    const iso = d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
    this.setData({ id: Number(q.id || 0), today: iso, examDate: iso });
  },

  onShow() { if (this.data.id) this.load(); },

  load() {
    return api.request('/api/courses/' + this.data.id).then((res) => {
      const chapters = (res.chapters || []).map((ch) => ({
        chapter: ch.chapter,
        items: ch.items.map((kp) => {
          const m = kp.mastery;
          return Object.assign({}, kp, {
            stars: '★'.repeat(Math.min(5, kp.importance || 3)),
            masteryClass: m === null || m === undefined ? '' : (m >= 80 ? 'ok' : (m >= 50 ? 'warn' : 'err')),
            masteryText: m === null || m === undefined ? '未练习' : '掌握 ' + m + '%',
          });
        }),
      }));
      this.setData({
        course: res.course,
        stats: res.stats || {},
        materials: res.materials || [],
        chapters: chapters,
      });
      wx.setNavigationBarTitle({ title: res.course.name });
    });
  },

  pickDate(e) { this.setData({ examDate: e.detail.value }); },

  inputMinutes(e) { this.setData({ minutes: Number(e.detail.value || 60) }); },

  upload() {
    const that = this;
    wx.chooseMessageFile({
      count: 1,
      type: 'file',
      extension: ['ppt', 'pptx', 'doc', 'docx', 'pdf', 'txt', 'xlsx', 'csv'],
      success(res) {
        const f = res.tempFiles[0];
        that.setData({ uploading: true });
        wx.showLoading({ title: '解析中…', mask: true });
        api.upload('/api/materials/upload', f.path, { course_id: String(that.data.id) })
          .then((d) => {
            wx.hideLoading();
            wx.showToast({
              title: d.ok ? ('+' + d.knowledge_count + ' 知识点 / ' + d.question_count + ' 题') : '未抽取到内容',
              icon: 'none',
            });
            that.load();
          })
          .catch(() => wx.hideLoading())
          .then(() => that.setData({ uploading: false }));
      },
    });
  },

  createPlan() {
    const that = this;
    wx.showLoading({ title: '生成中' });
    api.request('/api/plan/generate', {
      method: 'POST',
      data: { course_id: this.data.id, exam_date: this.data.examDate, daily_minutes: this.data.minutes },
    }).then(() => {
      wx.hideLoading();
      wx.showToast({ title: '计划已生成', icon: 'success' });
      setTimeout(() => wx.switchTab({ url: '/pages/plan/plan' }), 600);
    }).catch(() => wx.hideLoading());
  },

  practiceKp(e) {
    const kp = e.currentTarget.dataset.kp;
    wx.showLoading({ title: '组卷中' });
    api.request('/api/practice/start', {
      method: 'POST',
      data: { course_id: this.data.id, kp_id: Number(kp), count: 8 },
    }).then((res) => {
      wx.hideLoading();
      wx.navigateTo({ url: '/pages/quiz/quiz?attempt_id=' + res.attempt_id });
    }).catch(() => wx.hideLoading());
  },

  practiceAll() {
    wx.showLoading({ title: '组卷中' });
    api.request('/api/practice/start', { method: 'POST', data: { course_id: this.data.id, count: 10 } })
      .then((res) => {
        wx.hideLoading();
        wx.navigateTo({ url: '/pages/quiz/quiz?attempt_id=' + res.attempt_id });
      }).catch(() => wx.hideLoading());
  },

  exportOutline() {
    wx.showLoading({ title: '生成中' });
    api.request('/api/export/outline', { method: 'POST', data: { course_id: this.data.id } })
      .then((res) => {
        wx.hideLoading();
        wx.downloadFile({
          url: api.BASE_URL + '/api/download/' + res.export_id,
          header: { Authorization: 'Bearer ' + api.token() },
          success(dl) {
            wx.openDocument({ filePath: dl.tempFilePath, showMenu: true });
          },
        });
      }).catch(() => wx.hideLoading());
  },
});