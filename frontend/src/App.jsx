
import { useState, useRef, useEffect } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  Bot, Upload, FileText, MessageSquare, Languages,
  History, Settings, Send, Sparkles, Plus, Loader2,
  Moon, Sun, Trash2, Copy, Check, Menu, X,
  RefreshCw, Clock, FolderOpen
} from "lucide-react";
import "./App.css";

const API = "http://127.0.0.1:8000";

export default function App() {
  const [file, setFile] = useState(null);

  const [documentId, setDocumentId] = useState(
    () => localStorage.getItem("smartdoc_document_id") || ""
  );

  const [documentName, setDocumentName] = useState(
    () => localStorage.getItem("smartdoc_document_name") || ""
  );

  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [summary, setSummary] = useState("");

  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);

  const [error, setError] = useState("");
  const [dark, setDark] = useState(true);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [copied, setCopied] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);

  const fileRef = useRef(null);
  const endRef = useRef(null);

  // =====================================
  // SCROLL TO LATEST MESSAGE
  // =====================================

  useEffect(() => {
    endRef.current?.scrollIntoView({
      behavior: "smooth"
    });
  }, [messages, loading]);

  // =====================================
  // API REQUEST
  // =====================================

  async function apiRequest(url, options = {}) {
    let response;

    try {
      response = await fetch(`${API}${url}`, options);
    } catch {
      throw new Error(
        "Backend connection failed. Start Python server on port 8000."
      );
    }

    const result = await response.json().catch(() => ({}));

    if (!response.ok) {
      throw new Error(
        typeof result.detail === "string"
          ? result.detail
          : `Server Error: ${response.status}`
      );
    }

    return result;
  }

  // =====================================
  // LOAD SAVED CHAT HISTORY
  // =====================================

  async function loadHistory(id = documentId) {
    if (!id) {
      setError("Please upload a document first.");
      return;
    }

    setLoading(true);
    setError("");

    try {
      const result = await apiRequest(
        `/history/${encodeURIComponent(id)}`
      );

      const savedMessages = (result.history || []).flatMap(item => [
        {
          role: "user",
          text: item.question
        },
        {
          role: "assistant",
          text: item.answer
        }
      ]);

      setMessages(savedMessages);
      setSummary("");
      setHistoryOpen(true);
      setSidebarOpen(false);

      if (savedMessages.length === 0) {
        setError("No saved chat history found for this document.");
      }

    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  // =====================================
  // RESTORE HISTORY AFTER PAGE REFRESH
  // =====================================

  useEffect(() => {
    const savedId = localStorage.getItem("smartdoc_document_id");

    if (savedId) {
      loadHistory(savedId);
    }
  }, []);

  // =====================================
  // UPLOAD DOCUMENT
  // =====================================

  async function uploadDocument() {
    if (!file) {
      setError("Please select a PDF or DOCX file.");
      return;
    }

    setUploading(true);
    setError("");

    const data = new FormData();
    data.append("file", file);

    try {
      const result = await apiRequest("/upload", {
        method: "POST",
        body: data
      });

      if (!result.document_id) {
        throw new Error("Document ID was not received.");
      }

      const id = result.document_id;
      const name = result.filename || file.name;

      setDocumentId(id);
      setDocumentName(name);

      // Save active document information
      localStorage.setItem("smartdoc_document_id", id);
      localStorage.setItem("smartdoc_document_name", name);

      setSummary("");
      setHistoryOpen(false);

      setMessages([
        {
          role: "assistant",
          text:
            `**Document uploaded successfully!** 🎉\n\n` +
            `File: **${name}**\n\n` +
            `Your document is ready. You can now ask questions.`
        }
      ]);

    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  }

  // =====================================
  // ASK AI QUESTION
  // =====================================

  async function askQuestion(e) {
    e.preventDefault();

    const q = question.trim();

    if (!q || loading) return;

    if (!documentId) {
      setError("Please upload a document first.");
      return;
    }

    setQuestion("");
    setError("");
    setHistoryOpen(false);

    setMessages(prev => [
      ...prev,
      {
        role: "user",
        text: q
      }
    ]);

    setLoading(true);

    try {
      const result = await apiRequest("/ask", {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          question: q,
          document_id: documentId
        })
      });

      setMessages(prev => [
        ...prev,
        {
          role: "assistant",
          text: result.answer || "No answer received.",
          sources: result.sources || []
        }
      ]);

    } catch (err) {
      setMessages(prev => [
        ...prev,
        {
          role: "assistant",
          text: `**Error:** ${err.message}`
        }
      ]);
    } finally {
      setLoading(false);
    }
  }

  // =====================================
  // GENERATE SUMMARY
  // =====================================

  async function getSummary() {
    if (!documentId || loading) {
      if (!documentId) {
        setError("Please upload a document first.");
      }
      return;
    }

    setLoading(true);
    setError("");

    try {
      const result = await apiRequest("/summary", {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          document_id: documentId
        })
      });

      setSummary(result.summary || "No summary available.");

    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  // =====================================
  // DELETE SAVED HISTORY
  // =====================================

  async function deleteHistory() {
    if (!documentId) {
      setError("No active document selected.");
      return;
    }

    const confirmed = window.confirm(
      "Are you sure you want to permanently delete this document's chat history?"
    );

    if (!confirmed) return;

    setLoading(true);
    setError("");

    try {
      await apiRequest(
        `/history/${encodeURIComponent(documentId)}`,
        {
          method: "DELETE"
        }
      );

      setMessages([]);
      setSummary("");
      setHistoryOpen(false);

      setError("Chat history deleted successfully.");

    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  // =====================================
  // NEW CONVERSATION
  // =====================================

  function newConversation() {
    setMessages([]);
    setQuestion("");
    setSummary("");
    setError("");
    setHistoryOpen(false);
    setSidebarOpen(false);
  }

  // =====================================
  // CLEAR ACTIVE DOCUMENT
  // =====================================

  function clearDocument() {
    setFile(null);
    setDocumentId("");
    setDocumentName("");
    setMessages([]);
    setSummary("");
    setQuestion("");
    setError("");
    setHistoryOpen(false);

    localStorage.removeItem("smartdoc_document_id");
    localStorage.removeItem("smartdoc_document_name");

    if (fileRef.current) {
      fileRef.current.value = "";
    }
  }

  // =====================================
  // COPY TEXT
  // =====================================

  async function copyText(text) {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);

      setTimeout(() => {
        setCopied(false);
      }, 2000);

    } catch {
      setError("Unable to copy text.");
    }
  }

  // =====================================
  // USER INTERFACE
  // =====================================

  return (
    <div className={`app ${dark ? "dark" : "light"}`}>

      {/* SIDEBAR */}

      <aside className={`sidebar ${sidebarOpen ? "sidebar-open" : ""}`}>

        <div className="brand">

          <div className="brand-logo">
            <Bot size={27} />
          </div>

          <div className="brand-text">
            <h2>SmartDoc <span>AI</span></h2>
            <small>INTELLIGENT DOCUMENTS</small>
          </div>

          <button
            className="mobile-close"
            onClick={() => setSidebarOpen(false)}
          >
            <X size={20} />
          </button>

        </div>

        <button className="new-chat" onClick={newConversation}>
          <Plus size={19} />
          New Conversation
        </button>

        <div className="sidebar-section">

          <p className="nav-label">WORKSPACE</p>

          <button className="nav-item active">
            <MessageSquare size={19} />
            AI Assistant
          </button>

          <button
            className="nav-item"
            onClick={() => fileRef.current?.click()}
          >
            <FileText size={19} />
            My Documents
          </button>

          <button
            className={`nav-item ${historyOpen ? "active" : ""}`}
            onClick={() => loadHistory()}
            disabled={!documentId || loading}
          >
            <History size={19} />
            Chat History
          </button>

          <button
            className="nav-item"
            onClick={() => setError("Translation feature is coming soon.")}
          >
            <Languages size={19} />
            Translation
          </button>

        </div>

        <div className="sidebar-bottom">

          <button
            className="nav-item"
            onClick={() => setDark(!dark)}
          >
            {dark ? <Sun size={19} /> : <Moon size={19} />}
            {dark ? "Light Mode" : "Dark Mode"}
          </button>

          <div className="profile">

            <div className="profile-avatar">S</div>

            <div className="profile-info">
              <b>SmartDoc User</b>
              <small>Personal Workspace</small>
            </div>

            <Settings size={18} />

          </div>

        </div>

      </aside>

      {sidebarOpen && (
        <div
          className="sidebar-overlay"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* MAIN CONTENT */}

      <main className="main">

        <header className="topbar">

          <div className="top-left">

            <button
              className="menu-button"
              onClick={() => setSidebarOpen(true)}
            >
              <Menu size={22} />
            </button>

            <span className="workspace-label">
              <i className="online-dot" />
              AI Workspace
            </span>

          </div>

          <div className="top-actions">

            <span className="model-badge">
              <Sparkles size={16} />
              Gemini AI
            </span>

            <button
              className="icon-button"
              onClick={() => setDark(!dark)}
            >
              {dark ? <Sun size={19} /> : <Moon size={19} />}
            </button>

          </div>

        </header>

        <section className="content">

          {/* WELCOME */}

          <div className="welcome">

            <div className="welcome-icon">
              <Sparkles size={30} />
            </div>

            <p className="eyebrow">
              YOUR INTELLIGENT DOCUMENT ASSISTANT
            </p>

            <h1>
              Welcome to <span>SmartDoc AI</span>
            </h1>

            <p>
              Upload documents, ask questions and discover
              insights with your AI assistant.
            </p>

          </div>

          {/* WORKSPACE */}

          <div className="workspace-grid">

            {/* DOCUMENT PANEL */}

            <section className="panel upload-panel">

              <div className="panel-heading">

                <div className="heading-title">
                  <Upload size={21} />
                  <h3>Upload Document</h3>
                </div>

                <span className="tag">PDF / DOCX</span>

              </div>

              <label className="dropzone">

                <input
                  ref={fileRef}
                  type="file"
                  accept=".pdf,.docx"
                  onChange={e => {
                    setFile(e.target.files?.[0] || null);
                    setError("");
                  }}
                />

                <div className="upload-icon">
                  <Upload size={30} />
                </div>

                <b>
                  {file ? file.name : "Choose your document"}
                </b>

                <span>
                  {file
                    ? "Your file is ready to upload"
                    : "Click here to browse files"}
                </span>

                <small>
                  Supported formats: PDF and DOCX
                </small>

              </label>

              <button
                className="primary-btn full"
                onClick={uploadDocument}
                disabled={uploading || loading}
              >
                {uploading
                  ? <Loader2 className="spin" size={18} />
                  : <Upload size={18} />}

                {uploading ? "Uploading..." : "Upload Document"}
              </button>

              {documentId && (
                <p className="success-message">
                  <Check size={17} />
                  Document uploaded successfully
                </p>
              )}

              {documentName && (
                <div className="uploaded-file">

                  <FileText size={19} />

                  <span title={documentName}>
                    {documentName}
                  </span>

                  <button
                    onClick={clearDocument}
                    title="Remove active document"
                  >
                    <Trash2 size={17} />
                  </button>

                </div>
              )}

              <div className="document-actions">

                <h4>Document Tools</h4>

                <button
                  onClick={getSummary}
                  disabled={loading || !documentId}
                >
                  <Sparkles size={17} />
                  Generate AI Summary
                </button>

              </div>

              {documentId && (
                <div className="document-actions">

                  <h4>History Management</h4>

                  <button
                    onClick={() => loadHistory()}
                    disabled={loading}
                  >
                    <History size={17} />
                    View Saved History
                  </button>

                  <button
                    onClick={deleteHistory}
                    disabled={loading}
                  >
                    <Trash2 size={17} />
                    Delete Chat History
                  </button>

                </div>
              )}

              {error && (
                <div className="error-message">
                  {error}
                </div>
              )}

            </section>

            {/* CHAT PANEL */}

            <section className="panel chat-panel">

              <div className="panel-heading">

                <div className="heading-title">
                  <Bot size={22} />
                  <h3>
                    {historyOpen ? "Saved Chat History" : "AI Assistant"}
                  </h3>
                </div>

                <span className="tag green">
                  ● Online
                </span>

              </div>

              {historyOpen && (
                <div className="history-info">
                  <Clock size={15} />
                  Showing saved conversation
                  {documentName ? `: ${documentName}` : ""}
                </div>
              )}

              <div className="chat-messages">

                {messages.length === 0 ? (

                  <div className="empty-chat">

                    <div className="bot-circle">
                      {historyOpen
                        ? <History size={35} />
                        : <Bot size={35} />}
                    </div>

                    <h3>
                      {historyOpen
                        ? "No saved conversations"
                        : "How can I help you?"}
                    </h3>

                    <p>
                      {historyOpen
                        ? "Your previous questions and answers will appear here."
                        : "Upload a document and ask anything about its content."}
                    </p>

                    {!historyOpen && (
                      <>
                        <button
                          className="suggestion"
                          onClick={() => setQuestion("Summarize my document")}
                        >
                          <Sparkles size={15} />
                          Summarize my document
                        </button>

                        <button
                          className="suggestion"
                          onClick={() => setQuestion("Explain the important points")}
                        >
                          <FileText size={15} />
                          Explain important points
                        </button>
                      </>
                    )}

                  </div>

                ) : (

                  messages.map((msg, index) => (

                    <div
                      className={`message ${msg.role}`}
                      key={index}
                    >

                      <div className="message-icon">
                        {msg.role === "user"
                          ? "U"
                          : <Bot size={19} />}
                      </div>

                      <div className="message-body">

                        {msg.role === "assistant" ? (
                          <ReactMarkdown remarkPlugins={[remarkGfm]}>
                            {String(msg.text || "")}
                          </ReactMarkdown>
                        ) : (
                          msg.text
                        )}

                        {msg.sources?.length > 0 && (
                          <div className="sources">

                            <b>Sources</b>

                            {msg.sources.map((source, i) => (
                              <p key={i}>
                                {typeof source === "string"
                                  ? source
                                  : JSON.stringify(source)}
                              </p>
                            ))}

                          </div>
                        )}

                      </div>

                      {msg.role === "assistant" && (
                        <button
                          className="message-copy"
                          onClick={() => copyText(msg.text)}
                          title="Copy answer"
                        >
                          <Copy size={15} />
                        </button>
                      )}

                    </div>

                  ))

                )}

                {loading && (
                  <div className="loading-text">
                    <Loader2 className="spin" size={19} />
                    SmartDoc AI is thinking...
                  </div>
                )}

                <div ref={endRef} />

              </div>

              <form className="chat-input" onSubmit={askQuestion}>

                <input
                  value={question}
                  onChange={e => setQuestion(e.target.value)}
                  placeholder="Ask something about your document..."
                  disabled={loading || !documentId}
                />

                <button
                  type="submit"
                  disabled={loading || !question.trim() || !documentId}
                >
                  <Send size={19} />
                </button>

              </form>

              <p className="chat-note">
                Your questions and AI answers are saved in chat history.
              </p>

            </section>

          </div>

          {/* SUMMARY */}

          {summary && (
            <section className="panel summary-panel">

              <div className="summary-header">

                <h3>
                  <Sparkles size={21} />
                  Document Summary
                </h3>

                <button
                  className="copy-button"
                  onClick={() => copyText(summary)}
                >
                  {copied
                    ? <Check size={17} />
                    : <Copy size={17} />}

                  {copied ? "Copied" : "Copy Summary"}
                </button>

              </div>

              <div className="summary-content">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>
                  {summary}
                </ReactMarkdown>
              </div>

              <button
                className="refresh-button"
                onClick={getSummary}
                disabled={loading}
              >
                <RefreshCw size={16} />
                Regenerate Summary
              </button>

            </section>
          )}

          <footer>
            <span>SmartDoc AI © 2026</span>
            <span>Powered by Gemini AI</span>
          </footer>

        </section>

      </main>

    </div>
  );
}
