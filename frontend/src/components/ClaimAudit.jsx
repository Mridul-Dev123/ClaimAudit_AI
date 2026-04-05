import { useState, useEffect, useMemo } from "react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../utils/api";
import { useMutation } from "@tanstack/react-query";
import { motion, AnimatePresence } from "framer-motion";
import { Activity, CheckCircle, AlertCircle, FileCode, CheckCircle2, ShieldAlert } from "lucide-react";

function StatCard({ label, value, icon, index }) {
  return (
    <motion.article 
      className="stat-card"
      initial={{ opacity: 0, y: 15 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.1, duration: 0.4 }}
    >
      <span style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>{icon} {label}</span>
      <strong>{value}</strong>
    </motion.article>
  );
}

function decisionTone(decision) {
  if (decision === "APPROVED") return "success";
  if (decision === "PARTIAL") return "warning";
  if (decision === "REJECTED") return "danger";
  return "neutral";
}

export default function ClaimAudit() {
  const { baseUrl, session, setStatusMessage } = useAuth();
  const [claimFile, setClaimFile] = useState(null);

  const auditMutation = useMutation({
    mutationFn: async (file) => {
      const formData = new FormData();
      formData.append("file", file);
      return apiRequest(baseUrl, "/claims/audit", {
        method: "POST",
        token: session.token,
        body: formData,
        timeoutMs: 120_000,
      });
    },
    onSuccess: () => {
      setStatusMessage("Claim audit completed.");
    }
  });

  useEffect(() => {
    if (!session?.token) {
      setClaimFile(null);
      auditMutation.reset();
    }
  }, [session?.token]);

  async function handleClaimSubmit(event) {
    event.preventDefault();
    if (!claimFile || !session?.token) {
      return;
    }
    setStatusMessage("");
    auditMutation.mutate(claimFile);
  }

  const claimStats = useMemo(() => {
    const items = auditMutation.data?.audit_results || [];
    const totalApproved = items.reduce((sum, item) => sum + Number(item.approved_amount || 0), 0);
    const totalRejected = items.reduce((sum, item) => sum + Number(item.rejected_amount || 0), 0);
    const pendingCount = items.filter((item) => item.requires_manual_review).length;
    return { count: items.length, totalApproved, totalRejected, pendingCount };
  }, [auditMutation.data]);

  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <p className="eyebrow">03</p>
          <h2>Claim Audit <Activity size={24} style={{ display: "inline", verticalAlign: "middle", marginLeft: "8px", color: "var(--accent-color)" }} /></h2>
        </div>
        <p className="panel-note">Upload a bill image to run OCR, retrieve policy clauses, and audit line items.</p>
      </div>

      <form className="stack" onSubmit={handleClaimSubmit}>
        <label className="field">
          <span>Bill Image</span>
          <input type="file" accept=".jpg,.jpeg,.png,.webp,.bmp,image/*" onChange={(event) => setClaimFile(event.target.files?.[0] || null)} disabled={!session?.token} />
        </label>
        {auditMutation.error ? <p className="error-text">{auditMutation.error.message}</p> : null}
        <button className="primary-button" disabled={!session?.token || auditMutation.isPending || !claimFile} type="submit">
          {auditMutation.isPending ? "Auditing Bill..." : <><FileCode size={18} /> Run Claim Audit</>}
        </button>
      </form>

      <AnimatePresence mode="wait">
      {auditMutation.isSuccess && auditMutation.data ? (
        <motion.div 
          className="claim-results"
          initial={{ opacity: 0, scale: 0.98 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.4 }}
        >
          <div className="stats-grid">
            <StatCard index={0} icon={<FileCode size={16} />} label="Line Items" value={claimStats.count} />
            <StatCard index={1} icon={<CheckCircle2 size={16} />} label="Approved Amount" value={`INR ${claimStats.totalApproved.toFixed(2)}`} />
            <StatCard index={2} icon={<ShieldAlert size={16} />} label="Rejected Amount" value={`INR ${claimStats.totalRejected.toFixed(2)}`} />
            <StatCard index={3} icon={<AlertCircle size={16} />} label="Pending Review" value={claimStats.pendingCount} />
          </div>

          <motion.div 
            className="bill-summary"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.4 }}
          >
            <h3>Bill Summary</h3>
            <p>{auditMutation.data.bill_summary.patient_name} at {auditMutation.data.bill_summary.hospital_name}</p>
            <p>Bill date: {auditMutation.data.bill_summary.bill_date} | Total: INR {Number(auditMutation.data.bill_summary.total_amount || 0).toFixed(2)}</p>
          </motion.div>

          <div className="audit-table">
            {(auditMutation.data.audit_results || []).map((item, index) => (
              <motion.article 
                className="audit-row" 
                key={`${item.item_description}-${index}`}
                initial={{ opacity: 0, x: 20 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: 0.5 + index * 0.1, type: "spring", stiffness: 100 }}
              >
                <div className="audit-row-top">
                  <strong>{item.item_description}</strong>
                  <span className={`pill ${decisionTone(item.decision)}`} style={{ display: "flex", alignItems: "center", gap: "6px" }}>
                    {item.decision === "APPROVED" ? <CheckCircle size={14} /> : item.decision === "REJECTED" ? <ShieldAlert size={14} /> : <AlertCircle size={14} />}
                    {item.decision}
                  </span>
                </div>
                <div className="audit-metrics">
                   <span>Approved: INR {Number(item.approved_amount || 0).toFixed(2)}</span>
                   <span>Rejected: INR {Number(item.rejected_amount || 0).toFixed(2)}</span>
                   <span>Confidence: {(Number(item.confidence_score || 0) * 100).toFixed(0)}%</span>
                </div>
                <p className="evidence-note">Evidence: {item.evidence.rule_id} | Page {item.evidence.page}, Paragraph {item.evidence.paragraph}</p>
                <p>{item.evidence.snippet}</p>
                {item.requires_manual_review ? <p className="warning-text" style={{display: "flex", alignItems:"center", gap: "4px"}}><AlertCircle size={14} /> Manual review required for this item.</p> : null}
              </motion.article>
            ))}
          </div>
        </motion.div>
      ) : null}
      </AnimatePresence>
    </section>
  );
}
