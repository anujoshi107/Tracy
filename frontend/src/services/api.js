import axios from "axios";

const API = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "http://localhost:8000",
  timeout: 120000,
});

const PUBLIC_PATHS = new Set(["/", "/health"]);

let tokenGetter = null;
let unauthorizedHandler = null;

export const configureApiAuth = ({ getToken, onUnauthorized } = {}) => {
  tokenGetter = getToken || null;
  unauthorizedHandler = onUnauthorized || null;
};

const isPublicRequest = (url = "") => {
  const path = url.split("?")[0];
  return PUBLIC_PATHS.has(path);
};

API.interceptors.request.use(async (config) => {
  if (isPublicRequest(config.url)) {
    return config;
  }

  if (!tokenGetter) {
    const error = new Error("Authentication is not ready.");
    error.response = {
      status: 401,
      data: { detail: "Please sign in to access Tracy." },
    };
    throw error;
  }

  const token = await tokenGetter();
  if (!token) {
    const error = new Error("Session expired.");
    error.response = {
      status: 401,
      data: { detail: "Your session has expired. Please sign in again." },
    };
    unauthorizedHandler?.(error);
    throw error;
  }

  config.headers = config.headers || {};
  if (typeof config.headers.set === "function") {
    config.headers.set("Authorization", `Bearer ${token}`);
  } else {
    config.headers.Authorization = `Bearer ${token}`;
  }

  return config;
});

API.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error?.response?.status;
    const url = error?.config?.url || "";
    if (status === 401 && !isPublicRequest(url)) {
      unauthorizedHandler?.(error);
    }
    return Promise.reject(error);
  },
);

export const listKnowledgeBases = async () => {
  const response = await API.get("/api/knowledge-bases");
  return response.data;
};

export const createKnowledgeBase = async ({ name, description }) => {
  const response = await API.post("/api/knowledge-bases", {
    name,
    description: description?.trim() || null,
  });
  return response.data;
};

export const analyzeIncident = async ({ knowledgeBaseId, question, service }) => {
  const response = await API.post("/api/incidents/analyze", {
    knowledge_base_id: knowledgeBaseId,
    question,
    service: service?.trim() || null,
  });
  return response.data;
};

export const uploadKnowledge = async (file, { knowledgeBaseId, service, documentType } = {}) => {
  const formData = new FormData();
  formData.append("knowledge_base_id", knowledgeBaseId);
  formData.append("file", file);
  if (service?.trim()) {
    formData.append("service", service.trim());
  }
  if (documentType?.trim()) {
    formData.append("document_type", documentType.trim());
  }
  const response = await API.post("/api/knowledge/upload", formData);
  return response.data;
};

export const getKnowledgeStats = async (knowledgeBaseId) => {
  const response = await API.get("/api/knowledge/stats", {
    params: { knowledge_base_id: knowledgeBaseId },
  });
  return response.data;
};

export const runRetrievalEvaluation = async (knowledgeBaseId) => {
  const response = await API.get("/api/evaluation/retrieval", {
    params: { knowledge_base_id: knowledgeBaseId },
  });
  return response.data;
};

export const getHealth = async () => {
  const response = await API.get("/health");
  return response.data;
};

export default API;
