import React, { useState, useRef, useEffect } from 'react';
import Header from './components/Header';
import ExamplePrompts from './components/ExamplePrompts';
import MessageItem from './components/MessageItem';
import ChatInput from './components/ChatInput';
import { submitLegalQuery } from './api';
import './App.css';

export default function App() {
  const [messages, setMessages] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState(null);
  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isLoading]);

  const handleSendQuery = async (queryText) => {
    if (!queryText.trim() || isLoading) return;

    setErrorMessage(null);
    const userMsgId = Date.now().toString();
    const userMessage = {
      id: userMsgId,
      sender: 'user',
      text: queryText.trim(),
    };

    setMessages((prev) => [...prev, userMessage]);
    setIsLoading(true);

    try {
      const responseData = await submitLegalQuery(queryText.trim(), 'INDIA');
      const assistantMessage = {
        id: (Date.now() + 1).toString(),
        sender: 'assistant',
        data: responseData,
      };
      setMessages((prev) => [...prev, assistantMessage]);
    } catch (err) {
      console.error('API Error:', err);
      setErrorMessage(err.message || 'An unexpected error occurred while communicating with the backend.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleReset = () => {
    setMessages([]);
    setErrorMessage(null);
  };

  return (
    <div className="app-container">
      <Header />

      <main className="chat-main">
        {/* Welcome State when no messages */}
        {messages.length === 0 && (
          <div className="welcome-banner">
            <div className="welcome-icon">🌿</div>
            <h2 className="welcome-heading">Welcome to IP-SAKTI Sahayak</h2>
            <p className="welcome-text">
              An AI-assisted legal research environment for navigating the intersection of 
              <strong> Ayurvedic Intellectual Property Rights</strong>, <strong>Traditional Knowledge (Section 3(p))</strong>, 
              <strong> Access and Benefit Sharing (ABS)</strong>, and <strong>Ayurvedic drug/food regulations</strong> in India.
            </p>

            <ExamplePrompts onSelectPrompt={handleSendQuery} disabled={isLoading} />
          </div>
        )}

        {/* Message Stream */}
        <div className="messages-stream">
          {messages.map((msg) => (
            <MessageItem key={msg.id} message={msg} />
          ))}

          {/* Loading Indicator */}
          {isLoading && (
            <div className="message-wrapper message-assistant">
              <div className="assistant-card assistant-card-loading">
                <div className="loading-content">
                  <div className="spinner-large" />
                  <div className="loading-text-group">
                    <p className="loading-status">Retrieving and Verifying Legal Evidence...</p>
                    <p className="loading-substatus">
                      Query Framing ➔ Semantic Vector Retrieval ➔ Authority Reranking ➔ Two-Tier Verification
                    </p>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Error Banner */}
          {errorMessage && (
            <div className="error-banner">
              <span className="error-icon">⚠️</span>
              <div className="error-text-group">
                <strong>Inquiry Processing Error:</strong> {errorMessage}
              </div>
              <button 
                type="button" 
                onClick={() => setErrorMessage(null)} 
                className="btn-dismiss-error"
              >
                ✕
              </button>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>
      </main>

      <footer className="app-footer">
        <ChatInput 
          onSubmit={handleSendQuery} 
          isLoading={isLoading} 
          onReset={handleReset} 
          hasMessages={messages.length > 0} 
        />
      </footer>
    </div>
  );
}
