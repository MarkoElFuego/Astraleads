"use client"

import React, { useState } from "react"
import {
    Building2,
    Search,
    Download,
    ChevronDown,
    ChevronRight,
    MapPin,
    ExternalLink,
    Camera
} from "lucide-react"

export default function LeadCRM({ initialLeads }: any) {
    const [searchTerm, setSearchTerm] = useState("")
    const [statusFilter, setStatusFilter] = useState("All")
    const [expandedId, setExpandedId] = useState<string | null>(null)

    // Filter leads
    const filteredLeads = initialLeads.filter((lead: any) => {
        const matchesSearch = lead.architecture_studio?.toLowerCase().includes(searchTerm.toLowerCase()) ||
            lead.project_name?.toLowerCase().includes(searchTerm.toLowerCase()) ||
            lead.location_city?.toLowerCase().includes(searchTerm.toLowerCase())
        const matchesStatus = statusFilter === "All" || lead.status === statusFilter
        return matchesSearch && matchesStatus
    })

    const statuses = ["All", "new", "contacted", "meeting", "won", "lost"]

    const getScoreColor = (score: number) => {
        if (score < 5) return 'bg-rose-500/20 text-rose-300 border-rose-500/30'
        if (score < 8) return 'bg-amber-500/20 text-amber-300 border-amber-500/30'
        return 'bg-emerald-500/20 text-emerald-300 border-emerald-500/30'
    }

    return (
        <div className="flex flex-col h-full space-y-6">

            {/* Top Toolbar */}
            <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 bg-slate-900/50 p-4 rounded-2xl border border-white/5">
                <div className="flex items-center gap-3 w-full md:w-auto">
                    <div className="relative w-full md:w-80">
                        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
                        <input
                            type="text"
                            placeholder="Search studios, projects, locations..."
                            value={searchTerm}
                            onChange={(e) => setSearchTerm(e.target.value)}
                            className="w-full bg-slate-950 border border-white/10 rounded-xl py-2 pl-10 pr-4 text-sm text-white focus:outline-none focus:border-brand-500 transition-colors"
                        />
                    </div>
                </div>

                <div className="flex items-center gap-3 w-full md:w-auto">
                    <select
                        value={statusFilter}
                        onChange={(e) => setStatusFilter(e.target.value)}
                        className="bg-slate-950 border border-white/10 rounded-xl py-2 px-4 text-sm text-slate-300 focus:outline-none focus:border-brand-500 appearance-none cursor-pointer capitalize"
                    >
                        {statuses.map(s => <option key={s} value={s}>{s === "All" ? "All Statuses" : s}</option>)}
                    </select>

                    <button className="bg-brand-500 hover:bg-brand-400 text-slate-950 font-semibold py-2 px-4 rounded-xl text-sm flex items-center gap-2 transition-colors">
                        <Download className="w-4 h-4" /> Export Leads
                    </button>
                </div>
            </div>

            {/* CRM Table */}
            <div className="bg-slate-900/40 border border-white/5 rounded-2xl overflow-hidden flex-1 flex flex-col">
                <div className="overflow-x-auto">
                    <table className="w-full text-left border-collapse">
                        <thead>
                            <tr className="bg-slate-950/50 border-b border-white/5 text-slate-400 text-xs uppercase tracking-wider">
                                <th className="p-4 font-medium w-10"></th>
                                <th className="p-4 font-medium">Architecture Studio</th>
                                <th className="p-4 font-medium">Project Source</th>
                                <th className="p-4 font-medium text-center">Quality Score</th>
                                <th className="p-4 font-medium">CRM Status</th>
                                <th className="p-4 font-medium text-right">Action</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-white/5">
                            {filteredLeads.length === 0 ? (
                                <tr>
                                    <td colSpan={6} className="p-8 text-center text-slate-500">
                                        No architecture leads found.
                                    </td>
                                </tr>
                            ) : (
                                filteredLeads.map((lead: any) => {
                                    const isExpanded = expandedId === lead.id
                                    const score = lead.render_quality_score || 0

                                    return (
                                        <React.Fragment key={lead.id}>
                                            <tr
                                                className={`hover:bg-white/[0.02] transition-colors cursor-pointer ${isExpanded ? 'bg-white/[0.02]' : ''}`}
                                                onClick={() => setExpandedId(isExpanded ? null : lead.id)}
                                            >
                                                <td className="p-4 text-slate-500">
                                                    {isExpanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
                                                </td>
                                                <td className="p-4">
                                                    <div className="flex items-center gap-3">
                                                        <div className="w-8 h-8 rounded-lg bg-slate-800 flex items-center justify-center border border-white/5">
                                                            <Building2 className="w-4 h-4 text-brand-400" />
                                                        </div>
                                                        <span className="font-semibold text-slate-100">{lead.architecture_studio || "Unknown Studio"}</span>
                                                    </div>
                                                </td>
                                                <td className="p-4">
                                                    <div className="text-sm">
                                                        <p className="text-slate-200 font-medium max-w-[200px] truncate">{lead.project_name || "Unknown Project"}</p>
                                                        <p className="text-slate-500 flex items-center gap-1 text-xs mt-1">
                                                            <MapPin className="w-3 h-3" /> {lead.location_city || "Unknown Location"}
                                                        </p>
                                                    </div>
                                                </td>
                                                <td className="p-4 text-center">
                                                    <span className={`px-2.5 py-1 rounded-sm text-xs font-bold border inline-block ${getScoreColor(score)}`}>
                                                        {score}/10
                                                    </span>
                                                </td>
                                                <td className="p-4">
                                                    <span className="px-2.5 py-1 rounded bg-slate-800 border border-white/5 text-xs text-slate-300 font-medium uppercase tracking-wider inline-block">
                                                        {lead.status}
                                                    </span>
                                                </td>
                                                <td className="p-4 text-right">
                                                    <button className="text-brand-400 hover:text-brand-300 text-sm font-medium">
                                                        Prepare Pitch
                                                    </button>
                                                </td>
                                            </tr>

                                            {/* EXPANDED DETAILS */}
                                            {isExpanded && (
                                                <tr className="bg-slate-900/80 border-b border-white/5">
                                                    <td colSpan={6} className="p-0">
                                                        <div className="p-6 md:pl-16 grid grid-cols-1 md:grid-cols-2 gap-8 animate-in fade-in slide-in-from-top-2 duration-200">

                                                            {/* Left Col: The AI's Reasoning */}
                                                            <div className="space-y-4">
                                                                <div>
                                                                    <h4 className="text-xs uppercase tracking-wider text-slate-500 font-semibold mb-2 flex items-center gap-2">
                                                                        <Camera className="w-4 h-4" /> Visual Critique
                                                                    </h4>
                                                                    <p className="text-slate-300 text-sm leading-relaxed bg-slate-950 p-4 rounded-xl border border-white/5 italic">
                                                                        "{lead.critique || "No critique available."}"
                                                                    </p>
                                                                </div>
                                                                <div>
                                                                    <h4 className="text-xs uppercase tracking-wider text-brand-500 font-semibold mb-2 flex items-center gap-2">
                                                                        Generated Sales Pitch Angle
                                                                    </h4>
                                                                    <div className="flex items-start gap-3 bg-brand-500/10 text-brand-200 p-4 rounded-xl border border-brand-500/20 shadow-inner">
                                                                        <p className="text-sm font-medium leading-relaxed">{lead.pitch_angle || "No pitch provided."}</p>
                                                                    </div>
                                                                </div>
                                                            </div>

                                                            {/* Right Col: Project Context */}
                                                            <div className="space-y-4">
                                                                <div>
                                                                    <h4 className="text-xs uppercase tracking-wider text-slate-500 font-semibold mb-2">Project Tech Data</h4>
                                                                    <div className="bg-slate-950 p-4 rounded-xl border border-white/5">
                                                                        <div className="grid grid-cols-2 gap-4 text-sm">
                                                                            <div>
                                                                                <span className="text-slate-500 block mb-1">Status</span>
                                                                                <span className="text-white capitalize">{lead.project_status || "N/A"}</span>
                                                                            </div>
                                                                            <div>
                                                                                <span className="text-slate-500 block mb-1">Visuals Type</span>
                                                                                <span className="text-white capitalize">{lead.visuals_type || "N/A"}</span>
                                                                            </div>
                                                                            <div className="col-span-2">
                                                                                <span className="text-slate-500 block mb-1">Suspected Software</span>
                                                                                <span className="text-white">{lead.suspected_software || "Unknown/Photo"}</span>
                                                                            </div>
                                                                        </div>

                                                                        {lead.source_url && (
                                                                            <div className="mt-4 pt-4 border-t border-white/10">
                                                                                <a href={lead.source_url} target="_blank" rel="noreferrer" className="text-brand-400 text-sm flex items-center gap-1 hover:underline w-fit">
                                                                                    View Article Source <ExternalLink className="w-3 h-3" />
                                                                                </a>
                                                                            </div>
                                                                        )}
                                                                    </div>
                                                                </div>
                                                            </div>

                                                        </div>
                                                    </td>
                                                </tr>
                                            )}
                                        </React.Fragment>
                                    )
                                })
                            )}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    )
}
