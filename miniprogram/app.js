const api = require('./utils/api.js');

App({
  globalData: {
    user: null,
  },

  onLaunch() {
    const user = wx.getStorageSync('user');
    if (user) this.globalData.user = user;
    if (!api.token()) {
      wx.reLaunch({ url: '/pages/login/login' });
    }
  },

  setUser(user, token) {
    this.globalData.user = user;
    wx.setStorageSync('user', user);
    if (token) wx.setStorageSync('token', token);
  },

  clearUser() {
    this.globalData.user = null;
    wx.removeStorageSync('user');
    wx.removeStorageSync('token');
  },
});