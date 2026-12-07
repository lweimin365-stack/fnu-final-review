const api = require('../../utils/api.js');

Page({
  data: { plans: [], plan: null, days: [], loading: true },

  onShow() { this.load(); },

  onPullDownRefresh() { this.load().then(() => wx.stopPullDownRefresh()); },

  load() {
    return api.request('/api/plans').then((plans) => {
      if (!plans.length) {
        this.setData({ plans: [], plan: null, days: [], loading: false });
        return;
      }
      const active = plans.filter((p) => p.status === 'active')[0] || plans[0];
      this.loadPlan(active.id, plans);
    }).catch(() => this.setData({ loading: false }));
  },

  loadPlan(id, plans) {
    return api.request('/api/plans/' + id).then((res) => {
      this.setData({
        plans: plans || this.data.plans,
        plan: res.plan,
        days: res.days || [],
        loading: false,
      });
    });
  },

  switchPlan(e) {
    this.loadPlan(Number(e.currentTarget.dataset.id));
  },

  toggleTask(e) {
    const id = e.currentTarget.dataset.id;
    api.request('/api/plan-tasks/' + id + '/toggle', { method: 'POST' })
      .then(() => this.loadPlan(this.data.plan.id));
  },

  practice(e) {
    const ds = e.currentTarget.dataset;
    wx.showLoading({ title: '组卷中' });
    api.request('/api/practice/start', {
      method: 'POST',
      data: { course_id: this.data.plan.course_id, kp_id: Number(ds.kp), count: Number(ds.count) || 8 },
    }).then((res) => {
      wx.hideLoading();
      wx.navigateTo({ url: '/pages/quiz/quiz?attempt_id=' + res.attempt_id });
    }).catch(() => wx.hideLoading());
  },

  goCourses() { wx.switchTab({ url: '/pages/courses/courses' }); },
});