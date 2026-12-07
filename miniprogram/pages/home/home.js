const api = require('../../utils/api.js');
const app = getApp();

Page({
  data: {
    loading: true,
    school: '',
    plan: null,
    todayTasks: [],
    courses: [],
    mistakeCount: 0,
    avgMastery: 0,
    dayLeft: 0,
  },

  onShow() {
    this.load();
  },

  onPullDownRefresh() {
    this.load().then(() => wx.stopPullDownRefresh());
  },

  load() {
    return api.request('/api/home').then((res) => {
      const courses = res.courses || [];
      const avg = courses.length
        ? Math.round(courses.reduce((s, c) => s + (c.mastery || 0), 0) / courses.length)
        : 0;
      const plan = res.plan || null;
      this.setData({
        loading: false,
        school: res.school ? res.school.name : '',
        plan: plan,
        todayTasks: res.today_tasks || [],
        courses: courses,
        mistakeCount: res.mistake_count || 0,
        avgMastery: avg,
        dayLeft: plan ? Math.max(0, plan.days - plan.today_index) : 0,
      });
    }).catch(() => this.setData({ loading: false }));
  },

  toggleTask(e) {
    const id = e.currentTarget.dataset.id;
    api.request('/api/plan-tasks/' + id + '/toggle', { method: 'POST' }).then(() => this.load());
  },

  practice(e) {
    const ds = e.currentTarget.dataset;
    wx.showLoading({ title: '正在组卷' });
    api.request('/api/practice/start', {
      method: 'POST',
      data: { course_id: Number(ds.course), kp_id: Number(ds.kp), count: Number(ds.count) || 8 },
    }).then((res) => {
      wx.hideLoading();
      wx.navigateTo({ url: '/pages/quiz/quiz?attempt_id=' + res.attempt_id });
    }).catch(() => wx.hideLoading());
  },

  goCourse(e) {
    wx.navigateTo({ url: '/pages/course/course?id=' + e.currentTarget.dataset.id });
  },

  goMistakes() {
    wx.switchTab({ url: '/pages/mistakes/mistakes' });
  },
});