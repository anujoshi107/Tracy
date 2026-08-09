import axios from "axios";

const API = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "http://localhost:8000",
  timeout: 120000,
});

export const analyzeIncident = async ({ question, service }) => {
  const response = await API.post("/api/incidents/analyze", {
    question,
    service: service?.trim() || null,
  });
  return response.data;
};

export const uploadKnowledge = async (file) => {
  const formData = new FormData();
  formData.append("file", file);
  const response = await API.post("/api/knowledge/upload", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return response.data;
};

export const getKnowledgeStats = async () => {
  const response = await API.get("/api/knowledge/stats");
  return response.data;
};

export const runRetrievalEvaluation = async () => {
  const response = await API.get("/api/evaluation/retrieval");
  return response.data;
};

export const getHealth = async () => {
  const response = await API.get("/health");
  return response.data;
};

export default API;
