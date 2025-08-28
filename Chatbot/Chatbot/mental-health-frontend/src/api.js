// import OpenAI from "openai"; // added: OpenAI SDK
const API_BASE_URL = process.env.REACT_APP_API_URL || "http://localhost:5000";

export const startNewSession = async () => {
  const response = await fetch(`${API_BASE_URL}/start_session`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
  });
  const data = await response.json();
  return data.session_id;
};

export const sendMessage = async (message, sessionId) => {
  const response = await fetch(`${API_BASE_URL}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, session_id: sessionId }),
  });
  return await response.json();
};

export const getChatHistory = async (sessionId) => {
  const response = await fetch(`${API_BASE_URL}/history/${sessionId}`, {
    method: "GET",
    headers: { "Content-Type": "application/json" },
  });
  return await response.json();
};

export const submitFeedback = async (sessionId, feedback, usabilityRating) => {
  const response = await fetch(`${API_BASE_URL}/feedback`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      session_id: sessionId,
      feedback: feedback,
      usability_rating: usabilityRating,
    }),
  });
  return await response.json();
};