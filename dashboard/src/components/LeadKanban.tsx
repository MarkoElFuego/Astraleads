"use client"

import { useState } from "react"
import { updateLeadStatus } from "../app/actions/leadActions"
import { Building2, MapPin, Target, LayoutGrid, Clock, CheckCircle2, XCircle } from "lucide-react"

const STATUSES = [
    { id: "new", label: "New Lead", icon: Target, color: "text-blue-400", border: "border-blue-500/30", bg: "bg-blue-500/10" },
    { id: "contacted", label: "Contacted", icon: Clock, color: "text-amber-400", border: "border-amber-500/30", bg: "bg-amber-500/10" },
    { id: "meeting", label: "Meeting Scheduled", icon: LayoutGrid, color: "text-purple-400", border: "border-purple-500/30", bg: "bg-purple-500/10" },
    { id: "won", label: "Deal Won", icon: CheckCircle2, color: "text-emerald-400", border: "border-emerald-500/30", bg: "bg-emerald-500/10" },
    { id: "lost", label: "Lost", icon: XCircle, color: "text-rose-400", border: "border-rose-500/30", bg: "bg-rose-500/10" }
]

export default function LeadKanban({ initialLeads, projectsMap }: any) {
    // Local optimistic state
    const [leads, setLeads] = useState<any[]>(() =>
        initialLeads.map((l: any) => ({ ...l, status: l.status || "new" }))
    )
    const [draggedLead, setDraggedLead] = useState<any | null>(null)

    const handleDragStart = (e: React.DragEvent, lead: any) => {
        setDraggedLead(lead)
        e.dataTransfer.effectAllowed = "move"
    }

    const handleDragOver = (e: React.DragEvent) => {
        e.preventDefault() // Necessary to allow dropping
        e.dataTransfer.dropEffect = "move"
    }

    const handleDrop = async (e: React.DragEvent, statusId: string) => {
        e.preventDefault()
        if (!draggedLead || draggedLead.status === statusId) return

        const originalStatus = draggedLead.status

        // Optimistically update local state
        setLeads(prev => prev.map(l => l.id === draggedLead.id ? { ...l, status: statusId } : l))
        setDraggedLead(null)

        // Fire server action to update DB
        const res = await updateLeadStatus(draggedLead.id, statusId)
        if (!res.success) {
            // Revert if failed
            console.error("Failed to update status, revert.")
            setLeads(prev => prev.map(l => l.id === draggedLead.id ? { ...l, status: originalStatus } : l))
        }
    }

    return (
        <div className="flex h-[calc(100vh-140px)] overflow-x-auto overflow-y-hidden gap-6 pb-4 snap-x">
            {STATUSES.map(col => {
                const columnLeads = leads.filter(l => l.status === col.id)
                const ColIcon = col.icon

                return (
                    <div
                        key={col.id}
                        className={`flex-shrink-0 w-80 flex flex-col rounded-2xl border border-white/5 bg-slate-900/30 snap-center`}
                        onDragOver={handleDragOver}
                        onDrop={(e) => handleDrop(e, col.id)}
                    >
                        {/* Column Header */}
                        <div className={`p-4 border-b border-white/5 flex items-center justify-between`}>
                            <div className="flex items-center gap-2">
                                <ColIcon className={`w-4 h-4 ${col.color}`} />
                                <h3 className="font-semibold text-slate-200">{col.label}</h3>
                            </div>
                            <span className={`px-2 py-0.5 rounded-full text-xs font-bold ${col.bg} ${col.color}`}>
                                {columnLeads.length}
                            </span>
                        </div>

                        {/* Column Body */}
                        <div className="flex-1 p-3 overflow-y-auto space-y-3">
                            {columnLeads.map(lead => {
                                const renderScore = lead.render_quality_score || 0
                                return (
                                    <div
                                        key={lead.id}
                                        draggable
                                        onDragStart={(e) => handleDragStart(e, lead)}
                                        className="bg-slate-950 p-4 rounded-xl border border-white/10 hover:border-brand-500/50 cursor-grab transform transition-transform active:scale-95 shadow-md group"
                                    >
                                        <div className="flex items-start justify-between mb-3">
                                            <div className="flex items-center gap-2 text-white font-semibold flex-1 pr-2">
                                                <Building2 className="w-4 h-4 text-brand-400 shrink-0" />
                                                <span className="truncate">{lead.architecture_studio || "Unknown Studio"}</span>
                                            </div>
                                            <span className={`px-2 py-0.5 rounded text-[10px] uppercase font-bold text-white bg-slate-800 border ${renderScore < 5 ? 'border-rose-500/50 text-rose-300' :
                                                renderScore < 8 ? 'border-amber-500/50 text-amber-300' :
                                                    'border-emerald-500/50 text-emerald-300'
                                                }`}>
                                                {renderScore}/10
                                            </span>
                                        </div>

                                        <div className="space-y-2 mb-3">
                                            <p className="text-xs text-slate-300 line-clamp-2 leading-relaxed italic">
                                                "{lead.critique || "No critique available."}"
                                            </p>
                                        </div>

                                        <div className="mt-2 pt-2 border-t border-white/5 space-y-2">
                                            <div className="flex items-start gap-1">
                                                <span className="text-[10px] font-bold text-brand-400 uppercase tracking-widest leading-relaxed mt-0.5 shrink-0">Angle:</span>
                                                <p className="text-xs text-slate-400 line-clamp-2 leading-relaxed">
                                                    {lead.pitch_angle || "No pitch defined."}
                                                </p>
                                            </div>
                                        </div>

                                        <div className="mt-3 pt-3 border-t border-white/5 text-xs text-slate-500 flex items-center justify-between">
                                            <div className="flex items-center gap-1.5 min-w-0">
                                                <MapPin className="w-3 h-3 text-slate-500 shrink-0" />
                                                <span className="truncate">{lead.project_name || "Unknown"}</span>
                                            </div>
                                            <span className="shrink-0 px-1.5 py-0.5 bg-slate-800 text-slate-300 rounded uppercase">
                                                {lead.project_status || "N/A"}
                                            </span>
                                        </div>
                                    </div>
                                )
                            })}

                            {columnLeads.length === 0 && (
                                <div className="h-24 flex items-center justify-center text-slate-600 border border-dashed border-white/10 rounded-xl text-sm">
                                    Drop leads here
                                </div>
                            )}
                        </div>
                    </div>
                )
            })}
        </div>
    )
}
