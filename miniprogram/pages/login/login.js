const api = require('../../utils/api.js');
const app = getApp();

Page({
  data: {
    mode: 'login',
    student_no: '',
    password: '',
    name: '',
    major: '',
    class_name: '',
    loading: false,
  },

  onInput(e) {
    this.setData({ [e.currentTarget.dataset.field]: e.detail.value });
  },

  switchMode() {
    this.setData({ mode: this.data.mode === 'login' ? 'register' : 'login' });
  },

  submit() {
    const d = this.data;
    if (d.loading) return;
    if (!d.student_no || !d.password) {
      wx.showToast({ title: '请输入学号和密码', icon: 'none' });
      return;
    }
    if (d.mode === 'register' && !d.name) {
      wx.showToast({ title: '请输入姓名', icon: 'none' });
      return;
    }
    this.setData({ loading: true });
    const path = d.mode === 'login' ? '/api/auth/login' : '/api/auth/register';
    const body = d.mode === 'login'
      ? { student_no: d.student_no, password: d.password }
      : { student_no: d.student_no, password: d.password, name: d.name, major: d.major, class_name: d.class_name };

    api.request(path, { method: 'POST', data: body })
      .then((res) => {
        app.setUser(res.user, res.token);
        wx.switchTab({ url: '/pages/home/home' });
      })
      .catch(() => {})
      .then(() => this.setData({ loading: false }));
  },

  demoLogin() {
    this.setData({ student_no: '2021115071', password: '123456', mode: 'login' });
    this.submit();
  },
});