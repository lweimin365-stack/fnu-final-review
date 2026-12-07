const api = require('../../utils/api.js');

Page({
  data: { courses: [], courseId: 0, list: [], loading: true, pending: 0 },

  onShow() { this.load(); },

  onPullDownRefresh() { this.load().then(() => wx.stopPullDownRefresh()); },

  load() {
    const q = this.data.courseId ? '?course_id=' + this.data.courseId : '';
    return Promise.all([api.request('/api/mistakes' + q), api.request('/api/home')])
      .then((res) => {
        const list = (res[0] || []).map((r) => ({
          question_id: r.question_id,
          course: r.course,
          knowledge: r.knowledge,
          type: { single: '单选', multiple: '多选', judge: '判断', fill: '填空', short: '简答' }[r.type] || r.type,
          stem: r.stem,
          options: (r.options || []).slice().sort((a, b) => String(a.key).localeCompare(String(b.key))),
          answer: r.answer,
          answerText: r.type === 'judge' ? (r.answer === 'T' ? '正确' : '错误') : r.answer,
          analysis: r.analysis,
          wrong: r.wrong,
          mastered: r.mastered,
        }));
        this.setData({
          courses: (res[1] && res[1].courses) || [],
          list: list,
          pending: list.filter((x) => !x.mastered).length,
          loading: false,
        });
      }).catch(() => this.setData({ loading: false }));
  },

  filterCourse(e) {
    const id = Number(e.currentTarget.dataset.id);
    this.setData({ courseId: id }, () => this.load());
  },

  master(e) {
    const qid = e.currentTarget.dataset.id;
    api.request('/api/mistakes/' + qid + '/master', { method: 'POST' }).then(() => this.load());
  },

  exportBook() {
    const q = this.data.courseId ? '?course_id=' + this.data.courseId : '';
    wx.showLoading({ title: '生成中' });
    api.request('/api/export/mistakes' + q, { method: 'POST' })
      .then((res) => {
        wx.hideLoading();
        wx.downloadFile({
          url: api.BASE_URL + '/api/download/' + res.export_id,
          header: { Authorization: 'Bearer ' + api.token() },
          success(dl) { wx.openDocument({ filePath: dl.tempFilePath, showMenu: true }); },
        });
      }).catch(() => wx.hideLoading());
  },
});