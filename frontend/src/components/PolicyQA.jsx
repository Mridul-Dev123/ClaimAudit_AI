import { useState, useEffect } from "react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../utils/api";
import { useMutation } from "@tanstack/react-query";
import { motion, AnimatePresence } from "framer-motion";
import { MessageSquare, CheckCircle2, AlertTriangle, Search } from "lucide-react";

export default function PolicyQA() {
  const { baseUrl, session } = useAuth();
  const [question, setQuestion] = useState("");

  const qaMutation = useMutation({
    mutationFn: async (q) => {
      return apiRequest(baseUrl, "/policies/ask", {
        method: "POST",
        token: session?.token,
        body: { question: q },
        timeoutMs: 20_000,
      });
    }
  });

  useEffect(() => {
    if (!session?.token) {
      setQuestion("");
      qaMutation.reset();
    }
  }, [session?.token]);

  async function handleQuestionSubmit(event) {
    event.preventDefault();
    if (!question.trim() || !session?.token) return;
    qaMutation.mutate(question.trim());
  }

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <p className="eyebrow">02</p>
          <h2>Policy Q&amp;A <MessageSquare size={24} style={{ display: "inline", verticalAlign: "middle", marginLeft: "8px", color: "var(--accent-color)" }} /></h2>
        </div>
        <p className="panel-note">Ask the backend what the uploaded policy appears to allow, limit, or exclude.</p>
      </div>

      <form className="stack" onSubmit={handleQuestionSubmit}>
        <label className="field">
          <span>Coverage Question</span>
          <textarea rows="4" value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Example: Is knee replacement surgery covered and what is the limit?" disabled={!session?.token} />
        </label>
        {qaMutation.error ? <p className="error-text">{qaMutation.error.message}</p> : null}
        <button className="primary-button" disabled={!session?.token || qaMutation.isPending} type="submit">
          {qaMutation.isPending ? "Searching Policy..." : <><Search size={18} /> Ask Policy</>}
        </button>
      </form>

      <AnimatePresence mode="wait">
        {qaMutation.isSuccess && qaMutation.data ? (
          <motion.div 
            className="answer-card"
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.4, ease: "easeOut" }}
          >
            <div className="answer-summary">
              <span className={qaMutation.data.requires_manual_review ? "pill warning" : "pill success"} style={{ display: "flex", alignItems: "center", gap: "6px" }}>
                {qaMutation.data.requires_manual_review ? <AlertTriangle size={14} /> : <CheckCircle2 size={14} />}
                {qaMutation.data.requires_manual_review ? "Manual review recommended" : "High-confidence answer"}
              </span>
              <p>{qaMutation.data.answer}</p>
            </div>
            <div className="citation-list">
              {(qaMutation.data.citations || []).map((citation, idx) => (
                <motion.article 
                  className="citation-card" 
                  key={`${citation.rule_id}-${citation.page}-${citation.paragraph}`}
                  initial={{ opacity: 0, x: -10 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: idx * 0.1, duration: 0.3 }}
                >
                  <strong>{citation.rule_id}</strong>
                  <span>Page {citation.page}, Paragraph {citation.paragraph}</span>
                  <p>{citation.snippet}</p>
                </motion.article>
              ))}
            </div>
          </motion.div>
        ) : null}
      </AnimatePresence>
    </section>
  );
}
