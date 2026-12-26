import axios from "axios";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "/api";

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
});

api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem("hr_assistant_token");
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      const currentPath = window.location.pathname;
      if (currentPath !== "/login") {
        localStorage.removeItem("hr_assistant_token");
        localStorage.removeItem("hr_assistant_user");
        window.dispatchEvent(new Event("hr-auth-expired"));
      }
    }
    return Promise.reject(error);
  }
);

export const authAPI = {
  login: (credentials) => api.post("/auth/login", credentials),
  register: (payload) => api.post("/auth/register", payload),
  profile: () => api.get("/auth/profile"),
};

export const chatAPI = {
  sendMessage: (message, conversationId = null) =>
    api.post("/chat/message", {
      message,
      conversation_id: conversationId,
    }),
  getHistory: () => api.get("/chat/history"),
  getConversation: (id) => api.get(`/chat/history/${id}`),
  clearAllHistory: () => api.delete("/chat/history"),
  deleteConversation: (id) => api.delete(`/chat/history/${id}`),
  submitFeedback: (messageId, feedback, comment = "") =>
    api.post(`/chat/messages/${messageId}/feedback`, { feedback, comment }),
  regenerateMessage: (messageId) =>
    api.post(`/chat/messages/${messageId}/regenerate`),
  summarizeConversation: (conversationId) =>
    api.post(`/chat/conversations/${conversationId}/summary`),
};

export const documentsAPI = {
  list: (params = {}) => api.get("/documents", { params }),
  get: (id) => api.get(`/documents/${id}`),
  upload: (formData, onUploadProgress = undefined) =>
    api.post("/documents/upload", formData, {
      headers: { "Content-Type": "multipart/form-data" },
      onUploadProgress,
    }),
  delete: (id) => api.delete(`/documents/${id}`),
};

export const ticketsAPI = {
  create: (payload) => api.post("/tickets", payload),
  list: (params = {}) => api.get("/tickets", { params }),
  get: (id) => api.get(`/tickets/${id}`),
  updateStatus: (id, payload) => api.put(`/tickets/${id}/status`, payload),
  assign: (id, assignedToId) =>
    api.put(`/tickets/${id}/assign`, { assigned_to_id: assignedToId }),
};

export const agentAssistAPI = {
  analyze: (payload) => api.post("/agent-assist/analyze", payload),
  decide: (logId, action, finalResponse = "") =>
    api.post(`/agent-assist/suggestions/${logId}/decision`, {
      action,
      final_response: finalResponse,
    }),
  logs: () => api.get("/agent-assist/logs"),
  summarizeConversation: (conversationId) =>
    api.post(`/agent-assist/conversations/${conversationId}/summary`),
};

export const workflowsAPI = {
  status: () => api.get("/workflows/status"),
  runHrQuery: (query, autoCreateTicket = false) =>
    api.post("/workflows/hr-query", { query, auto_create_ticket: autoCreateTicket }),
  escalate: (payload) => api.post("/workflows/escalate", payload),
  executions: () => api.get("/workflows/executions"),
  notifications: () => api.get("/workflows/notifications"),
  markRead: (id) => api.put(`/workflows/notifications/${id}/read`),
};

export const adminAPI = {
  employees: () => api.get("/admin/employees"),
  updateRole: (userId, role) => api.put(`/admin/employees/${userId}/role`, { role }),
  conversations: () => api.get("/admin/conversations"),
  conversationDetail: (id) => api.get(`/admin/conversations/${id}`),
  analytics: () => api.get("/admin/analytics"),
};

export const dashboardAPI = {
  stats: () => api.get("/dashboard/stats"),
};

export const systemAPI = {
  health: () => api.get("/health"),
};

export default api;
