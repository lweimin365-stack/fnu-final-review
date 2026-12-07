// 统一请求封装：自动带 token、统一错误提示
const { BASE_URL } = require('../config.js');

function token() {
  return wx.getStorageSync('token') || '';
}

function request(path, options) {
  options = options || {};
  return new Promise(function (resolve, reject) {
    wx.request({
      url: BASE_URL + path,
      method: options.method || 'GET',
      data: options.data || {},
      header: Object.assign(
        { 'content-type': 'application/json', Authorization: 'Bearer ' + token() },
        options.header || {}
      ),
      success: function (res) {
        if (res.statusCode >= 200 && res.statusCode < 300) {
          resolve(res.data);
          return;
        }
        if (res.statusCode === 401) {
          wx.removeStorageSync('token');
          wx.reLaunch({ url: '/pages/login/login' });
        }
        const msg = (res.data && res.data.detail) || ('请求失败 ' + res.statusCode);
        wx.showToast({ title: String(msg).slice(0, 20), icon: 'none' });
        reject(new Error(msg));
      },
      fail: function (err) {
        wx.showToast({ title: '网络异常，请检查后端地址', icon: 'none' });
        reject(err);
      },
    });
  });
}

function upload(path, filePath, formData) {
  return new Promise(function (resolve, reject) {
    wx.uploadFile({
      url: BASE_URL + path,
      filePath: filePath,
      name: 'file',
      formData: formData || {},
      header: { Authorization: 'Bearer ' + token() },
      success: function (res) {
        let data = {};
        try { data = JSON.parse(res.data); } catch (e) { data = {}; }
        if (res.statusCode >= 200 && res.statusCode < 300) resolve(data);
        else {
          wx.showToast({ title: (data.detail || '上传失败').slice(0, 20), icon: 'none' });
          reject(new Error(data.detail || '上传失败'));
        }
      },
      fail: function (err) {
        wx.showToast({ title: '上传失败', icon: 'none' });
        reject(err);
      },
    });
  });
}

module.exports = { request: request, upload: upload, token: token, BASE_URL: BASE_URL };