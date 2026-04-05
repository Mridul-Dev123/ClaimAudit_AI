import { useRef, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../utils/api";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { motion, AnimatePresence } from "framer-motion";
import { Upload, RefreshCw, FileText, Shield, Trash2 } from "lucide-react";

export default function PolicyIndex() {
  const { baseUrl, session, setStatusMessage } = useAuth();
  const [policyFile, setPolicyFile] = useState(null);
  const fileInputRef = useRef(null);
  const queryClient = useQueryClient();

  const { data: policyDocuments = [], isLoading: isPoliciesLoading, refetch, isFetching } = useQuery({
    queryKey: ["policies", session?.token],
    queryFn: () => apiRequest(baseUrl, "/policies", { token: session.token, timeoutMs: 15_000 }),
    enabled: !!session?.token,
  });

  const uploadMutation = useMutation({
    mutationFn: async (file) => {
      const formData = new FormData();
      formData.append("file", file);
      return apiRequest(baseUrl, "/policies/upload", {
        method: "POST",
        token: session.token,
        body: formData,
        timeoutMs: 120_000,
      });
    },
    onSuccess: (result) => {
      setStatusMessage(`Policy indexed: ${result.original_filename}`);
      setPolicyFile(null);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
      queryClient.invalidateQueries({ queryKey: ["policies"] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (documentId) =>
      apiRequest(baseUrl, `/policies/${documentId}`, {
        method: "DELETE",
        token: session.token,
        timeoutMs: 15_000,
      }),
    onSuccess: (result) => {
      setStatusMessage(`Removed: ${result.filename}`);
      queryClient.invalidateQueries({ queryKey: ["policies"] });
    },
    onError: (err) => {
      setStatusMessage(`Delete failed: ${err.message}`);
    },
  });

  async function handlePolicyUpload(event) {
    event.preventDefault();
    if (!policyFile || !session?.token) {
      return;
    }
    setStatusMessage("");
    uploadMutation.mutate(policyFile);
  }

  return (
    <section className="panel panel-span">
      <div className="panel-header">
        <div>
          <p className="eyebrow">01</p>
          <h2>Policy Index <Shield size={24} style={{ display: "inline", verticalAlign: "middle", marginLeft: "8px", color: "var(--accent-color)" }} /></h2>
        </div>
        <p className="panel-note">Upload policy PDFs and inspect what has been indexed for the signed-in user.</p>
      </div>

      <div className="panel-grid">
        <form className="stack" onSubmit={handlePolicyUpload}>
          <label className="field">
            <span>Policy PDF</span>
            <input ref={fileInputRef} type="file" accept=".pdf,application/pdf" onChange={(event) => setPolicyFile(event.target.files?.[0] || null)} disabled={!session?.token} />
          </label>
          {uploadMutation.error ? <p className="error-text">{uploadMutation.error.message}</p> : null}
          <button className="primary-button" type="submit" disabled={!session?.token || uploadMutation.isPending || !policyFile}>
            {uploadMutation.isPending ? "Indexing Policy..." : <><Upload size={18} /> Upload and Index</>}
          </button>
        </form>

        <div className="document-strip">
          <div className="document-strip-header">
            <h3>Indexed Policies</h3>
            <button className="ghost-button" type="button" onClick={() => refetch()} disabled={!session?.token || isFetching}>
               <RefreshCw size={16} className={isFetching ? "spin" : ""} /> Refresh
            </button>
          </div>
          {!session?.token ? (
             <p className="muted-text">Sign in to view your policy library.</p>
          ) : policyDocuments.length === 0 ? (
             <p className="muted-text">{isPoliciesLoading ? "Loading policy library..." : "No indexed policies yet."}</p>
          ) : (
            <div className="document-list">
              <AnimatePresence>
                {policyDocuments.map((document, index) => (
                  <motion.article 
                    className="document-card" 
                    key={document.document_id}
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, x: -20 }}
                    transition={{ delay: index * 0.05, duration: 0.3 }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "8px" }}>
                      <div style={{ flex: 1, minWidth: 0 }}>
                        <strong><FileText size={16} style={{display: "inline", marginRight: "4px"}} /> {document.original_filename}</strong>
                        <p style={{ fontSize: "0.75rem", opacity: 0.6, marginTop: "4px", wordBreak: "break-all" }}>{document.stored_path}</p>
                        <span style={{ fontSize: "0.75rem", opacity: 0.5 }}>{new Date(document.uploaded_at).toLocaleString()}</span>
                      </div>
                      <button
                        className="ghost-button"
                        type="button"
                        title="Remove this policy from the index"
                        disabled={deleteMutation.isPending}
                        onClick={() => {
                          if (window.confirm(`Remove "${document.original_filename}" from the index?`)) {
                            deleteMutation.mutate(document.document_id);
                          }
                        }}
                        style={{ color: "var(--error-color, #e05c5c)", flexShrink: 0, padding: "4px 8px" }}
                      >
                        <Trash2 size={16} />
                      </button>
                    </div>
                  </motion.article>
                ))}
              </AnimatePresence>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
