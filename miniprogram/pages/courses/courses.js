const api = require('../../utils/api.js');

Page({
  data: { courses: [], loading: true },

  onShow() { this.load(); },

  onPullDownRefresh() {
    this.load().then(() => wx.stopPullDownRefresh());
  },

  load() {
    return api.request('/api/home').then((res) => {
      this.setData({ courses: res.courses || [], loading: false });
    }).catch(() => this.setData({ loading: false }));
  },

  goCourse(e) {
    wx.navigateTo({ url: '/pages/course/course?id=' + e.currentTarget.dataset.id });
  },
});