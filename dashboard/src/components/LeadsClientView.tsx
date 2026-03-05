"use client"

import { useState } from "react"
import LeadTable from "./LeadTable"
import LeadKanban from "./LeadKanban"
import { LayoutList, Trello } from "lucide-react"

export default function LeadsClientView({ initialLeads }: any) {
    const [view, setView] = useState<"table" | "board">("table")

    return (
        <div className="flex flex-col h-full">
            {/* View Toggle */}
            <div className="flex items-center gap-2 mb-6">
                <div className="bg-slate-900/50 p-1 rounded-xl border border-white/5 inline-flex">
                    <button
                        onClick={() => setView("table")}
                        className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-colors ${view === "table" ? "bg-slate-800 text-brand-400 shadow-sm" : "text-slate-400 hover:text-slate-200"
                            }`}
                    >
                        <LayoutList className="w-4 h-4" /> CRM List
                    </button>
                    <button
                        onClick={() => setView("board")}
                        className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-colors ${view === "board" ? "bg-slate-800 text-brand-400 shadow-sm" : "text-slate-400 hover:text-slate-200"
                            }`}
                    >
                        <Trello className="w-4 h-4" /> Sales Pipeline
                    </button>
                </div>
            </div>

            {/* Workspace */}
            <div className="flex-1 min-h-0">
                {view === "table" ? (
                    <LeadTable initialLeads={initialLeads} />
                ) : (
                    <LeadKanban initialLeads={initialLeads} />
                )}
            </div>
        </div>
    )
}
