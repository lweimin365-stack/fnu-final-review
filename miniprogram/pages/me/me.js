const api = require('../../utils/api.js');
const app = getApp();

Page({
  data: { user: {}, avatarText: '同', stats: { courses: 0, mistakes: 0, mastery: 0 } },

  onShow() {
    const user = app.globalData.user || wx.getStorageSync('user') || {};
    this.setData({ user: user, avatarText: (user.name || '同').slice(0, 1) });
    api.request('/api/home').then((res) => {
      const courses = res.courses || [];
      this.setData({
        stats: {
          courses: courses.length,
          mistakes: res.mistake_count || 0,
          mastery: courses.length
            ? Math.round(courses.reduce((s, c) => s + (c.mastery || 0), 0) / courses.length)
            : 0,
        },
      });
    });
  },

  exportOutline() {
    api.request('/api/home').then((res) => {
      const c = (res.courses || [])[0];
      if (!c) return;
      wx.showLoading({ title: '生成中' });
      api.request('/api/export/outline', { method: 'POST', data: { course_id: c.id } })
        .then((r) => {
          wx.hideLoading();
          wx.downloadFile({
            url: api.BASE_URL + '/api/download/' + r.export_id,
            header: { Authorization: 'Bearer ' + api.token() },
            success(dl) { wx.openDocument({ filePath: dl.tempFilePath, showMenu: true }); },
          });
        }).catch(() => wx.hideLoading());
    });
  },

  exportMistakes() {
    wx.showLoading({ title: '生成中' });
    api.request('/api/export/mistakes', { method: 'POST' })
      .then((r) => {
        wx.hideLoading();
        wx.downloadFile({
          url: api.BASE_URL + '/api/download/' + r.export_id,
          header: { Authorization: 'Bearer ' + api.token() },
          success(dl) { wx.openDocument({ filePath: dl.tempFilePath, showMenu: true }); },
        });
      }).catch(() => wx.hideLoading());
  },

  logout() {
    wx.showModal({
      title: '退出登录',
      content: '确定退出当前账号吗？',
      success: (r) => {
        if (!r.confirm) return;
        api.request('/api/auth/logout', { method: 'POST' }).catch(() => {});
        app.clearUser();
        wx.reLaunch({ url: '/pages/login/login' });
      },
    });
  },
});