import React, { useState, useRef, useEffect } from "react";
import { sendMessage, startNewSession, submitFeedback, getChatHistory } from "./api";
import "./App.css";
// import OpenAI from "openai"; // added: OpenAI SDK
const ChatInterface = () => {
  const [messages, setMessages] = useState([]);
  const [inputMessage, setInputMessage] = useState("");
  const [sessionId, setSessionId] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const messagesEndRef = useRef(null);

  // Initialize a new session or load existing session on component mount
  useEffect(() => {
    const initChat = async () => {
      // Check if there's a saved session ID in localStorage
      const savedSessionId = localStorage.getItem('chatSessionId');
      
      if (savedSessionId) {
        // Load existing session
        try {
          setSessionId(savedSessionId);
          const historyData = await getChatHistory(savedSessionId);
          
          if (historyData && historyData.messages && historyData.messages.length > 0) {
            // Transform database messages to the format used by the component
            const formattedMessages = historyData.messages.map(msg => ({
              text: msg.content,
              sender: msg.role === 'assistant' ? 'bot' : 'user',
              crisisDetected: msg.crisis_detected
            }));
            
            setMessages(formattedMessages);
          } else {
            // If no messages found, start with welcome message
            setMessages([
              {
                text: "Welcome back! I'm here to listen in a safe and anonymous space. How are you feeling today?",
                sender: "bot",
              },
            ]);
          }
        } catch (error) {
          console.error("Error loading chat history:", error);
          // If error loading history, create new session
          createNewSession();
        }
      } else {
        // Create new session if no saved session ID
        createNewSession();
      }
    };
    
    const createNewSession = async () => {
      const newSessionId = await startNewSession();
      setSessionId(newSessionId);
      // Save session ID to localStorage
      localStorage.setItem('chatSessionId', newSessionId);
      
      setMessages([
        {
          text: "Hello. I'm here to listen in a safe and anonymous space. How are you feeling today?",
          sender: "bot",
        },
      ]);
    };
    
    initChat();
  }, []);

  // Scroll to bottom of chat whenever messages change
  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  const handleSendMessage = async (e) => {
    e.preventDefault();
    if (inputMessage.trim() === "" || !sessionId || isLoading) return;

    const userMessage = { text: inputMessage, sender: "user" };
    setMessages((prevMessages) => [...prevMessages, userMessage]);
    setInputMessage("");
    setIsLoading(true);

    try {
      const data = await sendMessage(inputMessage, sessionId);
      const botMessage = {
        text: data.response,
        sender: "bot",
        crisisDetected: data.crisis_detected,
      };
      setMessages((prevMessages) => [...prevMessages, botMessage]);
    } catch (error) {
      console.error("Error sending message:", error);
      const errorMessage = {
        text: "Sorry, I'm having trouble connecting. Please check your internet and try again.",
        sender: "bot",
      };
      setMessages((prevMessages) => [...prevMessages, errorMessage]);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="chat-container">
      <div className="chat-header">
        <h2>Mental Health Support Assistant</h2>
        <p>Anonymous • 24/7 • Here to Listen</p>
      </div>
      <div
        className="chat-messages"
        style={{ display: "flex", flexDirection: "column" }}
      >
        {messages.map((message, index) => (
          <div key={index} className={`message ${message.sender}`}>
            {message.text}
            {message.crisisDetected && (
              <div className="crisis-alert">⚠️ Crisis Resources Provided</div>
            )}
          </div>
        ))}
        {isLoading && <div className="message bot">Thinking...</div>}
        <div ref={messagesEndRef} />
      </div>
      <form onSubmit={handleSendMessage} className="chat-input-form">
        <input
          type="text"
          value={inputMessage}
          onChange={(e) => setInputMessage(e.target.value)}
          placeholder="Type your message here..."
          autoComplete="off"
          disabled={isLoading}
        />
        <button type="submit" disabled={isLoading}>
          Send
        </button>
      </form>
    </div>
  );
};

export default ChatInterface;