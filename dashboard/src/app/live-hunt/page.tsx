"use client"

import { useState, useRef, useEffect } from "react"
import { Search, Loader2, Factory, Terminal, Save, XCircle, CheckCircle } from "lucide-react"

export default function LiveHuntPage() {
    const [query, setQuery] = useState("")
    const [isHunting, setIsHunting] = useState(false)
    const [logs, setLogs] = useState<{ id: number, text: string, type: "info" | "success" | "warning" | "error" }[]>([])
    const [leads, setLeads] = useState<any[]>([])
    const logEndRef = useRef<HTMLDivElement>(null)

    const addLog = (text: string, type: "info" | "success" | "warning" | "error" = "info") => {
        setLogs(prev => [...prev, { id: Date.now() + Math.random(), text, type }])
    }

    // Auto-scroll logs
    useEffect(() => {
        logEndRef.current?.scrollIntoView({ behavior: "smooth" })
    }, [logs])

    const startHunt = async (e: React.FormEvent) => {
        e.preventDefault()
        if (!query.trim()) return

        setIsHunting(true)
        setLogs([])
        setLeads([])
        addLog(`Initiating Jina.ai Hunter Sequence... Target: "${query}"`, "info")

        try {
            const response = await fetch('/api/live-hunt', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ query })
            })

            const reader = response.body?.getReader()
            const decoder = new TextDecoder()
            let buffer = ""

            if (!reader) throw new Error("Stream not available")

            while (true) {
                const { done, value } = await reader.read()
                if (done) break

                buffer += decoder.decode(value, { stream: true })
                const parts = buffer.split("\n\n")
                buffer = parts.pop() || ""

                for (const part of parts) {
                    const match = part.match(/event: (.*)\ndata: (.*)/)
                    if (match) {
                        const eventName = match[1]
                        const data = JSON.parse(match[2])

                        if (eventName === "log") {
                            addLog(data.message, data.message.includes("⚠️") ? "warning" : data.message.includes("✅") ? "success" : "info")
                        } else if (eventName === "lead") {
                            setLeads(prev => [...prev, data])
                            addLog(`Lead Extracted: ${data.project_metadata?.architecture_studio || "Unknown Studio"}`, "success")
                        } else if (eventName === "error") {
                            addLog(`ERROR: ${data.message}`, "error")
                            setIsHunting(false)
                        } else if (eventName === "done") {
                            setIsHunting(false)
                        }
                    }
                }
            }
        } catch (err: any) {
            addLog(`System Failure: ${err.message}`, "error")
            setIsHunting(false)
        }
    }

    const saveLead = async (lead: any) => {
        // Here we will eventually send the lead to the DB using a Server Action
        addLog(`Mock Save: ${lead.project_metadata.architecture_studio} locked into CRM Pipeline.`, "success")
        // Remove from current UI
        setLeads(prev => prev.filter(l => l.url !== lead.url))
    }

    return (
        <div className="min-h-screen bg-slate-950 flex flex-col p-6">
            <header className="mb-8 flex items-center justify-between">
                <div className="flex items-center gap-3">
                    <div className="p-3 bg-brand-500/10 rounded-xl border border-brand-500/20 shadow-[0_0_15px_rgba(59,130,246,0.3)]">
                        <Factory className="w-8 h-8 text-brand-400" />
                    </div>
                    <div>
                        <h1 className="text-3xl font-bold tracking-tight text-white flex items-center gap-2">
                            Gemini Factory <span className="text-brand-400 font-mono text-xl tracking-widest">LIVE_HUNT</span>
                        </h1>
                        <p className="text-slate-400 text-sm mt-1">
                            Real-time Deep Web Architecture Lead Extraction powered by Jina.ai & Gemini 3.1 Flash-Lite
                        </p>
                    </div>
                </div>
            </header>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 flex-1 min-h-0">

                {/* Left Panel: Controls & Terminal */}
                <div className="lg:col-span-1 flex flex-col gap-6">
                    {/* Search Panel */}
                    <div className="bg-slate-900 border border-white/5 rounded-2xl p-5 shadow-lg relative overflow-hidden">
                        <div className="absolute top-0 left-0 w-full h-1 bg-gradient-to-r from-brand-500 via-purple-500 to-emerald-500 opacity-50" />
                        <h2 className="text-lg font-semibold text-white mb-4 flex items-center gap-2">
                            <Search className="w-5 h-5 text-brand-400" /> Target Parameters
                        </h2>
                        <form onSubmit={startHunt} className="space-y-4">
                            <div>
                                <label className="block text-xs font-medium text-slate-400 uppercase tracking-wider mb-2">
                                    Search Query (Jina s.jina.ai)
                                </label>
                                <input
                                    type="text"
                                    value={query}
                                    onChange={(e) => setQuery(e.target.value)}
                                    placeholder="e.g. new residential architecture site:archdaily.com"
                                    className="w-full bg-slate-950 border border-white/10 rounded-lg px-4 py-3 text-slate-200 focus:outline-none focus:border-brand-500 focus:ring-1 focus:ring-brand-500 transition-all font-mono text-sm"
                                    disabled={isHunting}
                                />
                            </div>
                            <button
                                type="submit"
                                disabled={isHunting || !query.trim()}
                                className="w-full bg-brand-600 hover:bg-brand-500 text-white font-medium py-3 rounded-lg flex items-center justify-center gap-2 transition-all disabled:opacity-50 disabled:cursor-not-allowed uppercase tracking-wider text-sm shadow-[0_0_10px_rgba(59,130,246,0.2)]"
                            >
                                {isHunting ? (
                                    <><Loader2 className="w-4 h-4 animate-spin" /> Harvesting Nodes...</>
                                ) : (
                                    <>Initiate Hunt</>
                                )}
                            </button>
                        </form>
                    </div>

                    {/* Terminal Log Output */}
                    <div className="bg-[#0a0f18] border border-slate-800 rounded-2xl p-4 flex-1 flex flex-col font-mono text-xs shadow-inner">
                        <div className="flex items-center gap-2 mb-3 border-b border-slate-800 pb-2">
                            <Terminal className="w-4 h-4 text-slate-500" />
                            <span className="text-slate-500 uppercase tracking-widest font-semibold">Gemini 3.1 Flash-Lite Extraction Log</span>
                        </div>
                        <div className="flex-1 overflow-y-auto pr-2 space-y-2">
                            {logs.length === 0 && (
                                <p className="text-slate-600">Awaiting hunt initialization...</p>
                            )}
                            {logs.map(log => (
                                <div key={log.id} className="leading-relaxed">
                                    <span className="text-slate-600 mr-2">[{new Date(log.id).toISOString().substring(11, 19)}]</span>
                                    <span className={`
                                        ${log.type === 'info' ? 'text-slate-300' : ''}
                                        ${log.type === 'success' ? 'text-emerald-400' : ''}
                                        ${log.type === 'warning' ? 'text-amber-400' : ''}
                                        ${log.type === 'error' ? 'text-rose-400' : ''}
                                    `}>
                                        {log.text}
                                    </span>
                                </div>
                            ))}
                            <div ref={logEndRef} />
                        </div>
                    </div>
                </div>

                {/* Right Panel: Extracted Leads */}
                <div className="lg:col-span-2 bg-slate-900/50 border border-white/5 rounded-2xl p-6 shadow-xl flex flex-col">
                    <h2 className="text-lg font-semibold text-white mb-6 flex items-center justify-between">
                        <span>Harvested Targets <span className="ml-2 text-brand-400 bg-brand-500/10 px-2 py-0.5 rounded text-sm">{leads.length}</span></span>
                        {isHunting && (
                            <span className="flex items-center gap-2 text-xs text-brand-400">
                                <span className="relative flex h-3 w-3">
                                    <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-brand-400 opacity-75"></span>
                                    <span className="relative inline-flex rounded-full h-3 w-3 bg-brand-500"></span>
                                </span>
                                SCANNING MULTIMODAL VECTORS
                            </span>
                        )}
                    </h2>

                    <div className="flex-1 overflow-y-auto space-y-4 pr-2">
                        {leads.length === 0 && !isHunting && (
                            <div className="h-48 flex flex-col items-center justify-center text-slate-500 border border-dashed border-white/10 rounded-xl">
                                <Factory className="w-12 h-12 mb-3 text-slate-700" />
                                <p>Factory floor is empty. Initiate a hunt to generate leads.</p>
                            </div>
                        )}

                        {leads.map((lead, idx) => {
                            const meta = lead.project_metadata || {}
                            const analysis = lead.lead_analysis || lead["3d_lead_analysis"] || {}
                            const renderScore = analysis.render_quality_score || 0

                            return (
                                <div key={idx} className="bg-slate-950 border border-white/10 rounded-xl p-5 hover:border-brand-500/50 transition-colors group flex flex-col lg:flex-row gap-4">
                                    {/* Score Box */}
                                    <div className="flex flex-col items-center justify-center shrink-0 w-24 h-24 rounded-lg bg-slate-900 border border-white/5 relative overflow-hidden">
                                        <div className={`absolute bottom-0 left-0 w-full opacity-20 ${renderScore < 5 ? 'bg-rose-500' : renderScore < 8 ? 'bg-amber-500' : 'bg-emerald-500'}`} style={{ height: `${(renderScore / 10) * 100}%` }} />
                                        <span className="text-xs text-slate-400 uppercase tracking-widest font-semibold mb-1 relative z-10">Quality</span>
                                        <span className={`text-3xl font-bold relative z-10 ${renderScore < 5 ? 'text-rose-400' : renderScore < 8 ? 'text-amber-400' : 'text-emerald-400'}`}>
                                            {renderScore}/10
                                        </span>
                                    </div>

                                    {/* Info */}
                                    <div className="flex-1 min-w-0">
                                        <div className="flex items-start justify-between mb-1">
                                            <h3 className="text-xl font-bold text-white truncate pr-4">
                                                {meta.architecture_studio || "Unknown Studio"}
                                            </h3>
                                            <span className="shrink-0 px-2 py-1 rounded bg-slate-800 text-xs text-slate-300 font-medium uppercase border border-white/5">
                                                {meta.project_status || "Unknown Status"}
                                            </span>
                                        </div>
                                        <p className="text-sm text-brand-300 font-medium mb-3 flex flex-wrap gap-2 items-center">
                                            <span className="truncate max-w-[200px]">{meta.project_name || "Unnamed Project"}</span>
                                            <span className="w-1 h-1 rounded-full bg-slate-600" />
                                            <span>{meta.location_city || "Unknown Location"}</span>
                                        </p>

                                        <div className="bg-slate-900 rounded-lg p-3 text-sm border border-white/5 mb-3">
                                            <p className="text-slate-300 italic">"{analysis.critique || "No critique available."}"</p>
                                        </div>

                                        <div className="flex items-center gap-2 mb-2">
                                            <span className="text-xs font-bold uppercase text-brand-400 tracking-wider">Sales Pitch:</span>
                                            <p className="text-sm text-white flex-1">{analysis.pitch_angle || "No pitch generated."}</p>
                                        </div>

                                        <p className="text-xs text-slate-500 mt-2 truncate">
                                            Jina Scrape Source: <a href={lead.url} target="_blank" className="hover:text-brand-400 underline decoration-white/20 underline-offset-2">{lead.url}</a>
                                        </p>
                                    </div>

                                    {/* Action */}
                                    <div className="flex lg:flex-col items-center justify-center gap-3 shrink-0 pt-4 border-t lg:border-t-0 lg:border-l border-white/5 lg:pl-4">
                                        {renderScore < 7 && meta.project_status !== "completed" ? (
                                            <button
                                                onClick={() => saveLead(lead)}
                                                className="w-full lg:w-32 bg-emerald-600 hover:bg-emerald-500 text-white font-medium py-3 rounded-lg flex items-center justify-center gap-2 transition-colors text-sm shadow-[0_0_10px_rgba(16,185,129,0.2)]"
                                            >
                                                <Save className="w-4 h-4" /> LOCK LEAD
                                            </button>
                                        ) : (
                                            <button
                                                className="w-full lg:w-32 bg-slate-800 text-slate-400 font-medium py-3 rounded-lg flex items-center justify-center gap-2 transition-colors text-sm cursor-not-allowed border border-white/5"
                                            >
                                                <XCircle className="w-4 h-4" /> SKIP
                                            </button>
                                        )}
                                    </div>
                                </div>
                            )
                        })}
                    </div>
                </div>
            </div>
        </div>
    )
}
