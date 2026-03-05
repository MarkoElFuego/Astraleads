"use client"

import { useState, useMemo } from "react"
import { Search, Building2, Mail, Download, MapPin, CheckCircle2, Megaphone } from "lucide-react"

export default function PitchClientView({ leads, projectsMap, detections }: any) {
    const [selectedBrand, setSelectedBrand] = useState("")
    const [searchTerm, setSearchTerm] = useState("")

    // 1. Extract all unique target brands from leads to populate the dropdown
    const allBrands = useMemo(() => {
        const brands = new Set<string>()
        leads.forEach((l: any) => {
            if (l.target_brand && l.target_brand.trim() !== "") {
                const parts = l.target_brand.split(/[/,]| and /i).map((p: string) => p.trim()).filter(Boolean)
                parts.forEach((p: string) => {
                    // Quick cleanups to avoid long junk
                    if (p.toLowerCase().includes("suppliers") || p.toLowerCase().includes("fabricators")) return
                    brands.add(p)
                })
            }
        })
        return Array.from(brands).sort()
    }, [leads])

    const filteredDropdown = allBrands.filter(b => b.toLowerCase().includes(searchTerm.toLowerCase()))

    // 2. Generate the pitch logic if a brand is selected
    const pitchData = useMemo(() => {
        if (!selectedBrand) return null

        const brandLower = selectedBrand.toLowerCase()

        // A) Find all studios that are listed as a target lead for this brand (fuzzy match)
        const targetedLeads = leads.filter((l: any) => {
            if (!l.target_brand) return false
            const parts = l.target_brand.split(/[/,]| and /i).map((p: string) => p.trim().toLowerCase())
            return parts.some((p: string) => p.includes(brandLower) || brandLower.includes(p))
        })
        const targetStudiosMap = new Map<string, any>()

        targetedLeads.forEach((l: any) => {
            const proj = projectsMap[l.project_id]
            if (proj && proj.architecture_studio) {
                const studioName = proj.architecture_studio
                if (!targetStudiosMap.has(studioName)) {
                    targetStudiosMap.set(studioName, {
                        name: studioName,
                        locations: new Set([`${proj.location_city}, ${proj.location_country}`]),
                        reasons: new Set([l.reason]),
                        projects: [proj]
                    })
                } else {
                    const existing = targetStudiosMap.get(studioName)
                    existing.locations.add(`${proj.location_city}, ${proj.location_country}`)
                    existing.reasons.add(l.reason)
                    existing.projects.push(proj)
                }
            }
        })

        const targetStudios = Array.from(targetStudiosMap.values())

        // B) Find all studios that ALREADY specify this brand (from detections)
        const existingClientsMap = new Map<string, any>()
        detections.forEach((d: any) => {
            if (d.brand) {
                const dParts = d.brand.split(/[/,]| and /i).map((p: string) => p.trim().toLowerCase())
                if (dParts.some((p: string) => p.includes(brandLower) || brandLower.includes(p))) {
                    const proj = projectsMap[d.project_id]
                    if (proj && proj.architecture_studio) {
                        existingClientsMap.set(proj.architecture_studio, proj)
                    }
                }
            }
        })
        const existingClients = Array.from(existingClientsMap.values())

        // C) Auto-generate a pitch email
        const topStudios = targetStudios.slice(0, 3).map(s => s.name).join(", ")
        const emailDraft = `Subject: Astralead Data: High-intent specification leads for ${selectedBrand}

Hi [Name] @ ${selectedBrand},

Our AI analysis of recent premium interior projects has identified several architecture studios that are heavily specifying competitors in your category. 

We generated a custom cohort of ${targetStudios.length} studios (including ${topStudios}) that represent immediate B2B pipeline opportunities for your sales team based on their recent project footprints.

Would you be open to a 10-minute call to review this data?

Best,
Astralead Team`

        return {
            targetStudios,
            existingClients,
            emailDraft,
            totalOppty: targetedLeads.length
        }

    }, [selectedBrand, leads, projectsMap, detections])


    return (
        <div className="flex h-full w-full">

            {/* Left Sidebar: Brand Selector */}
            <div className="w-80 border-r border-white/5 bg-slate-900/50 flex flex-col">
                <div className="p-4 border-b border-white/5">
                    <h3 className="text-sm font-semibold text-slate-300 uppercase tracking-widest mb-4">Select Target Client</h3>
                    <div className="relative">
                        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                        <input
                            type="text"
                            placeholder="Search brands..."
                            value={searchTerm}
                            onChange={(e) => setSearchTerm(e.target.value)}
                            className="w-full bg-slate-950 border border-white/10 rounded-xl py-2 pl-10 pr-4 text-sm text-white focus:outline-none focus:border-purple-500 transition-colors"
                        />
                    </div>
                </div>

                <div className="flex-1 overflow-y-auto p-2">
                    {filteredDropdown.map(brand => (
                        <button
                            key={brand}
                            onClick={() => setSelectedBrand(brand)}
                            className={`w-full text-left px-4 py-3 rounded-xl text-sm transition-all flex items-center justify-between group ${selectedBrand === brand
                                ? 'bg-purple-500/20 text-purple-300 font-medium border border-purple-500/30'
                                : 'text-slate-400 hover:bg-white/5 hover:text-slate-200 border border-transparent'
                                }`}
                        >
                            <span className="truncate">{brand}</span>
                            {selectedBrand === brand && <CheckCircle2 className="w-4 h-4 text-purple-400 shrink-0" />}
                        </button>
                    ))}
                    {filteredDropdown.length === 0 && (
                        <div className="p-4 text-center text-sm text-slate-600">No brands found.</div>
                    )}
                </div>
            </div>

            {/* Right Content: The Pitch Report */}
            <div className="flex-1 overflow-y-auto bg-slate-950/30 relative">
                {!pitchData ? (
                    <div className="h-full flex items-center justify-center flex-col text-slate-500">
                        <Megaphone className="w-16 h-16 mb-4 opacity-20" />
                        <p>Select a manufacturer from the list to generate their pitch dossier.</p>
                    </div>
                ) : (
                    <div className="p-8 max-w-4xl mx-auto space-y-10">

                        {/* Report Header */}
                        <div className="flex items-start justify-between">
                            <div>
                                <h2 className="text-4xl font-bold text-white tracking-tight mb-2">{selectedBrand}</h2>
                                <p className="text-slate-400">B2B Sales Target Dossier generated by Astralead AI</p>
                            </div>
                            <button className="flex items-center gap-2 px-4 py-2 bg-purple-600 hover:bg-purple-500 text-white rounded-xl text-sm font-medium transition-colors shadow-lg shadow-purple-500/20">
                                <Download className="w-4 h-4" /> Export Report
                            </button>
                        </div>

                        {/* Summary Stats */}
                        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                            <div className="bg-slate-900 border border-white/5 rounded-2xl p-6">
                                <p className="text-slate-400 text-xs font-semibold uppercase tracking-wider mb-2">Target Studios</p>
                                <p className="text-3xl font-bold text-white">{pitchData.targetStudios.length}</p>
                            </div>
                            <div className="bg-slate-900 border border-white/5 rounded-2xl p-6">
                                <p className="text-slate-400 text-xs font-semibold uppercase tracking-wider mb-2">Total Project Leads</p>
                                <p className="text-3xl font-bold text-purple-400">{pitchData.totalOppty}</p>
                            </div>
                            <div className="bg-slate-900 border border-white/5 rounded-2xl p-6">
                                <p className="text-slate-400 text-xs font-semibold uppercase tracking-wider mb-2">Existing Clients</p>
                                <p className="text-3xl font-bold text-emerald-400">{pitchData.existingClients.length}</p>
                            </div>
                        </div>

                        {/* Email Pitch Draft */}
                        <div>
                            <h3 className="text-lg font-semibold text-white mb-4 flex items-center gap-2">
                                <Mail className="w-5 h-5 text-slate-400" /> Outreach Draft
                            </h3>
                            <div className="bg-slate-900 border border-slate-700/50 rounded-2xl p-6 text-sm text-slate-300 font-mono whitespace-pre-wrap leading-relaxed">
                                {pitchData.emailDraft}
                            </div>
                        </div>

                        {/* Target Studios List */}
                        <div>
                            <h3 className="text-lg font-semibold text-white mb-4 flex items-center gap-2">
                                <Target className="w-5 h-5 text-purple-400" /> High-Priority Targets
                            </h3>
                            <p className="text-sm text-slate-400 mb-6">Studios heavily specifying competitors in {selectedBrand}'s category.</p>

                            <div className="space-y-4">
                                {pitchData.targetStudios.map((studio: any, idx: number) => (
                                    <div key={idx} className="bg-slate-900/50 border border-white/5 rounded-2xl p-5 hover:bg-white/[0.02] transition-colors">
                                        <div className="flex items-start justify-between mb-4">
                                            <div>
                                                <h4 className="text-white font-medium text-lg">{studio.name}</h4>
                                                <p className="text-sm text-slate-400 flex items-center gap-1 mt-1">
                                                    <MapPin className="w-3 h-3" /> {Array.from(studio.locations).filter(l => l !== "undefined, undefined").join(" | ") || "Global"}
                                                </p>
                                            </div>
                                            <div className="px-3 py-1 bg-purple-500/10 text-purple-400 border border-purple-500/20 Rounded-full text-xs font-medium">
                                                {studio.projects.length} Lead(s)
                                            </div>
                                        </div>
                                        <div className="bg-slate-950 rounded-xl p-4 border border-white/5 text-sm text-slate-300">
                                            <span className="text-slate-500 font-medium mr-2">AI Reason:</span>
                                            {String(Array.from(studio.reasons)[0] || "")}
                                        </div>
                                    </div>
                                ))}
                                {pitchData.targetStudios.length === 0 && (
                                    <p className="text-slate-500 italic">No target studios identified yet.</p>
                                )}
                            </div>
                        </div>

                    </div>
                )}
            </div>
        </div>
    )
}

function Target({ className }: any) {
    return (
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
            <circle cx="12" cy="12" r="10" />
            <circle cx="12" cy="12" r="6" />
            <circle cx="12" cy="12" r="2" />
        </svg>
    )
}
