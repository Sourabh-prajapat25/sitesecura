"use client";

import React, { useState, useEffect } from "react";
import {
  LifeBuoy,
  Mail,
  RefreshCw,
  CheckCircle2,
  Clock,
  AlertCircle,
  MessageSquare,
} from "lucide-react";
import { AdminLayout } from "@/components/AdminLayout";
import { api } from "@/lib/api";
import { AdminSupportTicketMessage } from "@/types";

export default function AdminSupportPage() {
  const [activeTab, setActiveTab] = useState<"tickets" | "contacts">("tickets");
  const [tickets, setTickets] = useState<any[]>([]);
  const [contacts, setContacts] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedTicket, setSelectedTicket] = useState<any | null>(null);
  const [ticketMessages, setTicketMessages] = useState<AdminSupportTicketMessage[]>([]);
  const [messagesLoading, setMessagesLoading] = useState(false);
  const [replyBody, setReplyBody] = useState("");
  const [replyVisibility, setReplyVisibility] = useState<"public" | "internal">("public");
  const [sendingReply, setSendingReply] = useState(false);

  const loadData = async () => {
    try {
      setLoading(true);
      if (activeTab === "tickets") {
        const data = await api.getAdminSupportTickets();
        setTickets(data || []);
      } else {
        const data = await api.getAdminContacts();
        setContacts(data || []);
      }
    } catch (err) {
      console.error("Failed to load support inquiries:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [activeTab]);

  const handleUpdateTicketStatus = async (ticketId: string, nextStatus: string) => {
    try {
      await api.updateAdminSupportTicket(ticketId, { status: nextStatus });
      loadData();
    } catch (err: any) {
      alert(err.message || "Failed to update ticket.");
    }
  };

  const handleUpdateContactStatus = async (contactId: string, nextStatus: string) => {
    try {
      await api.updateAdminContact(contactId, { status: nextStatus });
      loadData();
    } catch (err: any) {
      alert(err.message || "Failed to update contact message.");
    }
  };

  const openTicketConversation = async (ticket: any) => {
    setSelectedTicket(ticket);
    setMessagesLoading(true);
    try {
      const msgs = await api.getAdminSupportTicketMessages(ticket.id);
      setTicketMessages(msgs || []);
    } catch (err) {
      console.error("Failed to load ticket messages:", err);
      setTicketMessages([]);
    } finally {
      setMessagesLoading(false);
    }
  };

  const handleSendAdminMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedTicket || !replyBody.trim()) return;
    setSendingReply(true);
    try {
      const created = await api.createAdminSupportTicketMessage(selectedTicket.id, {
        body: replyBody.trim(),
        visibility: replyVisibility,
      });
      setTicketMessages((prev) => [...prev, created]);
      setReplyBody("");
    } catch (err: any) {
      alert(err.message || "Failed to post support message.");
    } finally {
      setSendingReply(false);
    }
  };

  return (
    <AdminLayout>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-white tracking-tight">Support & Contact Inquiries</h1>
            <p className="text-xs text-slate-400 mt-1">
              Customer assistance tickets, escalation priority levels, and public website contact submissions.
            </p>
          </div>
          <button
            onClick={loadData}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-semibold rounded-xl transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </button>
        </div>

        {/* Tab Navigation */}
        <div className="flex items-center gap-2 border-b border-slate-800 pb-3">
          <button
            onClick={() => setActiveTab("tickets")}
            className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold transition-colors ${
              activeTab === "tickets"
                ? "bg-slate-800 text-white shadow-sm"
                : "text-slate-400 hover:text-white"
            }`}
          >
            <LifeBuoy className="w-4 h-4 text-sky-400" />
            <span>Support Tickets ({tickets.length})</span>
          </button>
          <button
            onClick={() => setActiveTab("contacts")}
            className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold transition-colors ${
              activeTab === "contacts"
                ? "bg-slate-800 text-white shadow-sm"
                : "text-slate-400 hover:text-white"
            }`}
          >
            <Mail className="w-4 h-4 text-emerald-400" />
            <span>Contact Submissions ({contacts.length})</span>
          </button>
        </div>

        {/* Tickets Content */}
        {activeTab === "tickets" && (
          <div className="bg-slate-950 rounded-2xl border border-slate-800 overflow-hidden shadow-xl">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-900 border-b border-slate-800 text-slate-400 uppercase tracking-wider">
                  <tr>
                    <th className="py-3 px-5">Subject & Details</th>
                    <th className="py-3 px-5">Requester</th>
                    <th className="py-3 px-5">Priority</th>
                    <th className="py-3 px-5">Status</th>
                    <th className="py-3 px-5">Created</th>
                    <th className="py-3 px-5 text-right">Update Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 font-medium text-slate-300">
                  {tickets.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="py-12 text-center text-slate-400">
                        No support tickets currently open.
                      </td>
                    </tr>
                  ) : (
                    tickets.map((t) => (
                      <tr key={t.id} className="hover:bg-slate-900/50 transition-colors">
                        <td className="py-3.5 px-5 max-w-sm">
                          <p className="font-bold text-white text-xs">{t.subject}</p>
                          <p className="text-[11px] text-slate-400 line-clamp-2 mt-0.5">{t.message}</p>
                        </td>
                        <td className="py-3.5 px-5 font-mono text-slate-300">
                          {t.user_email || "Anonymous"}
                        </td>
                        <td className="py-3.5 px-5">
                          <span
                            className={`capitalize px-2 py-0.5 rounded-full text-[10px] font-bold ${
                              t.priority === "urgent" || t.priority === "high"
                                ? "bg-red-950 text-red-400 border border-red-800"
                                : "bg-slate-800 text-slate-300"
                            }`}
                          >
                            {t.priority}
                          </span>
                        </td>
                        <td className="py-3.5 px-5">
                          <span
                            className={`capitalize px-2 py-0.5 rounded-full text-[10px] font-bold ${
                              t.status === "open"
                                ? "bg-amber-950 text-amber-400 border border-amber-800"
                                : t.status === "pending"
                                ? "bg-sky-950 text-sky-400 border border-sky-800"
                                : "bg-emerald-950 text-emerald-400 border border-emerald-800"
                            }`}
                          >
                            {t.status}
                          </span>
                        </td>
                        <td className="py-3.5 px-5 text-slate-400">
                          {new Date(t.created_at).toLocaleDateString()}
                        </td>
                        <td className="py-3.5 px-5 text-right">
                          <div className="inline-flex items-center gap-2">
                            <button
                              type="button"
                              onClick={() => openTicketConversation(t)}
                              className="inline-flex items-center gap-1 px-2.5 py-1 bg-sky-950/60 hover:bg-sky-900/70 text-sky-300 border border-sky-800/80 rounded-lg text-[11px] font-semibold cursor-pointer"
                            >
                              <MessageSquare className="w-3 h-3" />
                              <span>Thread</span>
                            </button>
                            <select
                              value={t.status}
                              onChange={(e) => handleUpdateTicketStatus(t.id, e.target.value)}
                              className="px-2.5 py-1 bg-slate-900 border border-slate-800 rounded-lg text-slate-300 text-[11px] font-semibold focus:outline-none focus:border-sky-500 capitalize"
                            >
                              <option value="open">Open</option>
                              <option value="pending">Pending</option>
                              <option value="closed">Closed / Resolved</option>
                            </select>
                          </div>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* Selected Ticket Conversation Panel */}
        {activeTab === "tickets" && selectedTicket && (
          <div className="bg-slate-950 rounded-2xl border border-slate-800 p-6 space-y-5 shadow-xl">
            <div className="flex items-start justify-between gap-4 border-b border-slate-800 pb-4">
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-sm font-bold text-white">{selectedTicket.subject}</h2>
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-bold uppercase bg-slate-800 text-slate-300">
                    {selectedTicket.status}
                  </span>
                </div>
                <p className="text-xs text-slate-400 mt-1">
                  Requester: {selectedTicket.user_email || "Authenticated User"}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedTicket(null)}
                className="text-xs text-slate-400 hover:text-white px-2.5 py-1 rounded-lg bg-slate-900 border border-slate-800"
              >
                Close Thread
              </button>
            </div>

            <div className="space-y-3 max-h-96 overflow-y-auto pr-1">
              <div className="p-3.5 rounded-xl bg-slate-900/90 border border-slate-800 text-xs">
                <div className="flex items-center justify-between gap-2 mb-1.5">
                  <span className="font-bold text-slate-200">Initial Customer Ticket</span>
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-bold uppercase bg-sky-950 text-sky-300 border border-sky-800">
                    public
                  </span>
                </div>
                <p className="text-slate-300 whitespace-pre-wrap">{selectedTicket.message}</p>
              </div>

              {messagesLoading ? (
                <p className="text-xs text-slate-400">Loading thread messages...</p>
              ) : (
                ticketMessages.map((m) => (
                  <div
                    key={m.id}
                    className={`p-3.5 rounded-xl border text-xs ${
                      m.visibility === "internal"
                        ? "bg-amber-950/30 border-amber-800/70"
                        : "bg-slate-900/70 border-slate-800"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 mb-1.5">
                      <span className="font-bold text-slate-200">
                        {m.author_name || m.author_email || m.author_type} ({m.author_type})
                      </span>
                      <div className="flex items-center gap-2">
                        <span
                          className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                            m.visibility === "internal"
                              ? "bg-amber-900/80 text-amber-200 border border-amber-700"
                              : "bg-emerald-950 text-emerald-300 border border-emerald-800"
                          }`}
                        >
                          {m.visibility === "internal" ? "Internal Note (Private)" : "Public Reply"}
                        </span>
                        <span className="text-[11px] text-slate-400">
                          {new Date(m.created_at).toLocaleString()}
                        </span>
                      </div>
                    </div>
                    <p className="text-slate-200 whitespace-pre-wrap">{m.body}</p>
                  </div>
                ))
              )}
            </div>

            <form onSubmit={handleSendAdminMessage} className="space-y-3 border-t border-slate-800 pt-4 text-xs">
              <div className="flex flex-wrap items-center gap-3">
                <label className="inline-flex items-center gap-2 cursor-pointer text-slate-200">
                  <input
                    type="radio"
                    name="admin-reply-visibility"
                    checked={replyVisibility === "public"}
                    onChange={() => setReplyVisibility("public")}
                  />
                  <span>Public Reply (Visible to customer &amp; sends email)</span>
                </label>
                <label className="inline-flex items-center gap-2 cursor-pointer text-amber-300">
                  <input
                    type="radio"
                    name="admin-reply-visibility"
                    checked={replyVisibility === "internal"}
                    onChange={() => setReplyVisibility("internal")}
                  />
                  <span>Internal Note (Staff-only, never emails customer)</span>
                </label>
              </div>
              <textarea
                rows={3}
                required
                value={replyBody}
                onChange={(e) => setReplyBody(e.target.value)}
                placeholder={
                  replyVisibility === "internal"
                    ? "Add an internal staff note (hidden from customer)..."
                    : "Write a public reply to the customer..."
                }
                className="w-full px-3.5 py-2.5 bg-slate-900 border border-slate-800 rounded-xl text-slate-100 text-xs focus:outline-none focus:border-sky-500"
              />
              <div className="flex justify-end">
                <button
                  type="submit"
                  disabled={sendingReply || !replyBody.trim()}
                  className={`px-4 py-2 rounded-xl font-semibold text-xs text-white disabled:opacity-50 cursor-pointer ${
                    replyVisibility === "internal"
                      ? "bg-amber-600 hover:bg-amber-700"
                      : "bg-sky-600 hover:bg-sky-700"
                  }`}
                >
                  {sendingReply
                    ? "Posting..."
                    : replyVisibility === "internal"
                    ? "Save Internal Note"
                    : "Send Public Reply"}
                </button>
              </div>
            </form>
          </div>
        )}

        {/* Contacts Content */}
        {activeTab === "contacts" && (
          <div className="bg-slate-950 rounded-2xl border border-slate-800 overflow-hidden shadow-xl">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-900 border-b border-slate-800 text-slate-400 uppercase tracking-wider">
                  <tr>
                    <th className="py-3 px-5">Sender</th>
                    <th className="py-3 px-5">Subject & Inquiries</th>
                    <th className="py-3 px-5">Status</th>
                    <th className="py-3 px-5">Submitted At</th>
                    <th className="py-3 px-5 text-right">Mark Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 font-medium text-slate-300">
                  {contacts.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="py-12 text-center text-slate-400">
                        No contact submissions recorded.
                      </td>
                    </tr>
                  ) : (
                    contacts.map((c) => (
                      <tr key={c.id} className="hover:bg-slate-900/50 transition-colors">
                        <td className="py-3.5 px-5">
                          <p className="font-semibold text-white">{c.name}</p>
                          <p className="font-mono text-slate-400 text-[11px]">{c.email}</p>
                        </td>
                        <td className="py-3.5 px-5 max-w-sm">
                          <p className="font-bold text-white text-xs">{c.subject}</p>
                          <p className="text-[11px] text-slate-400 line-clamp-2 mt-0.5">{c.message}</p>
                        </td>
                        <td className="py-3.5 px-5">
                          <span
                            className={`capitalize px-2 py-0.5 rounded-full text-[10px] font-bold ${
                              c.status === "new"
                                ? "bg-sky-950 text-sky-400 border border-sky-800"
                                : c.status === "reviewed"
                                ? "bg-amber-950 text-amber-400 border border-amber-800"
                                : "bg-emerald-950 text-emerald-400 border border-emerald-800"
                            }`}
                          >
                            {c.status}
                          </span>
                        </td>
                        <td className="py-3.5 px-5 text-slate-400">
                          {new Date(c.created_at).toLocaleDateString()}
                        </td>
                        <td className="py-3.5 px-5 text-right">
                          <select
                            value={c.status}
                            onChange={(e) => handleUpdateContactStatus(c.id, e.target.value)}
                            className="px-2.5 py-1 bg-slate-900 border border-slate-800 rounded-lg text-slate-300 text-[11px] font-semibold focus:outline-none focus:border-sky-500 capitalize"
                          >
                            <option value="new">New</option>
                            <option value="reviewed">Reviewed</option>
                            <option value="resolved">Resolved</option>
                          </select>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </AdminLayout>
  );
}
