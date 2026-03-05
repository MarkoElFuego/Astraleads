import { supabase } from "@/lib/supabase"
import { Building2, MapPin, Briefcase, Sofa, Lightbulb, Target, Hash } from "lucide-react"
import Link from "next/link"
import { notFound } from "next/navigation"

async function getStudioDossier(slug: string) {
    const studioName = decodeURIComponent(slug)

    const { data: projects, error: pErr } = await supabase
        .from("projects")
        .select("*")
        .eq("architecture_studio", studioName)

    if (pErr || !projects || projects.length === 0) {
        return null
    }

    const projectIds = projects.map(p => p.id)

    const { data: detections, error: dErr } = await supabase
        .from("detections")
        .select("*")
        .in("project_id", projectIds)

    const { data: leads, error: lErr } = await supabase
        .from("lead_opportunities")
        .select("*")
        .in("project_id", projectIds)

    // Aggregate Data
    const locations = new Set(projects.map(p => `${p.location_city}, ${p.location_country}`).filter(l => !l.includes("null")))
    const designers = new Set(projects.map(p => p.lead_designer).filter(Boolean))
    const styles = new Set(projects.flatMap(p => p.design_style || []).filter(Boolean))
    const tiers = new Set(projects.map(p => p.budget_tier).filter(Boolean))

    // Top Brands
    const brandCounts: Record<string, number> = {}
    detections?.forEach(d => {
        if (d.brand && d.brand !== "Custom" && d.brand.trim() !== "") {
            brandCounts[d.brand] = (brandCounts[d.brand] || 0) + 1
        }
    })
    const topBrands = Object.entries(brandCounts)
        .sort((a, b) => b[1] - a[1])
        .slice(0, 5)

    // Top Categories
    const catCounts: Record<string, number> = {}
    detections?.forEach(d => {
        if (d.category) catCounts[d.category] = (catCounts[d.category] || 0) + 1
    })
    const topCategories = Object.entries(catCounts)
        .sort((a, b) => b[1] - a[1])
        .slice(0, 3)

    return {
        name: studioName,
        projects,
        locations: Array.from(locations),
        designers: Array.from(designers),
        styles: Array.from(styles),
        tiers: Array.from(tiers),
        topBrands,
        topCategories,
        totalDetections: detections?.length || 0,
        totalLeads: leads?.length || 0
    }
}

export default async function StudioDossierPage({ params }: { params: { slug: string } }) {
    const dossier = await getStudioDossier(params.slug)

    if (!dossier) {
        notFound()
    }

    return (
        <div className="min-h-screen bg-slate-950 p-6 md:p-12 font-sans selection:bg-brand-500/30">

            <div className="mb-8">
                <Link href="/studios" className="text-brand-400 hover:text-brand-300 text-sm font-medium flex items-center gap-2 mb-6 w-fit">
                    &larr; Back to Studios Directory
                </Link>

                <div className="flex flex-col md:flex-row items-start justify-between gap-6 bg-slate-900/50 border border-white/5 rounded-3xl p-8">
                    <div>
                        <div className="flex items-center gap-3 mb-2">
                            <span className="px-3 py-1 bg-brand-500/10 text-brand-400 rounded-full text-xs font-bold tracking-wider uppercase border border-brand-500/20">
                                Target Dossier
                            </span>
                            {dossier.tiers.map(t => (
                                <span key={t} className="text-slate-500 text-xs lowercase border border-white/10 px-2 py-0.5 rounded-md">{t}</span>
                            ))}
                        </div>
                        <h1 className="text-4xl md:text-5xl font-bold text-white tracking-tight mb-4">
                            {dossier.name}
                        </h1>

                        <div className="flex flex-wrap items-center gap-6 text-slate-400 text-sm">
                            {(dossier.locations.length > 0) && (
                                <div className="flex items-center gap-2">
                                    <MapPin className="w-4 h-4 text-slate-500" />
                                    <span>{dossier.locations.join(" • ")}</span>
                                </div>
                            )}
                            {(dossier.designers.length > 0) && (
                                <div className="flex items-center gap-2">
                                    <Briefcase className="w-4 h-4 text-slate-500" />
                                    <span>Key Specifiers: <span className="text-slate-300">{dossier.designers.join(", ")}</span></span>
                                </div>
                            )}
                        </div>
                    </div>

                    {/* Quick Stats */}
                    <div className="flex gap-4 w-full md:w-auto overflow-x-auto pb-2 md:pb-0">
                        <div className="bg-slate-950 border border-white/5 rounded-2xl p-4 min-w-[120px]">
                            <p className="text-slate-500 text-xs font-semibold uppercase mb-1">Projects</p>
                            <p className="text-2xl font-bold text-white">{dossier.projects.length}</p>
                        </div>
                        <div className="bg-slate-950 border border-white/5 rounded-2xl p-4 min-w-[120px]">
                            <p className="text-slate-500 text-xs font-semibold uppercase mb-1">Detections</p>
                            <p className="text-2xl font-bold text-blue-400">{dossier.totalDetections}</p>
                        </div>
                        <div className="bg-slate-950 border border-white/5 rounded-2xl p-4 min-w-[120px]">
                            <p className="text-slate-500 text-xs font-semibold uppercase mb-1">Generated Leads</p>
                            <p className="text-2xl font-bold text-emerald-400">{dossier.totalLeads}</p>
                        </div>
                    </div>
                </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">

                {/* Left Column: DNA & Brands */}
                <div className="space-y-8">

                    {/* Design DNA */}
                    <div className="glass-panel p-6 rounded-3xl">
                        <h3 className="text-lg font-semibold text-white mb-6 flex items-center gap-2">
                            <Target className="w-5 h-5 text-brand-400" /> Studio DNA
                        </h3>

                        <div className="space-y-6">
                            <div>
                                <h4 className="text-xs font-bold text-slate-500 uppercase tracking-widest mb-3">Preferred Styles</h4>
                                <div className="flex flex-wrap gap-2">
                                    {dossier.styles.length > 0 ? dossier.styles.map(s => (
                                        <span key={s} className="px-3 py-1.5 bg-slate-800 text-slate-300 rounded-lg text-sm border border-white/5">
                                            {s}
                                        </span>
                                    )) : <span className="text-slate-500 text-sm italic">Not enough data to determine.</span>}
                                </div>
                            </div>

                            <div>
                                <h4 className="text-xs font-bold text-slate-500 uppercase tracking-widest mb-3">Top Product Categories</h4>
                                <div className="space-y-3">
                                    {dossier.topCategories.map(([cat, count], idx) => (
                                        <div key={idx} className="flex justify-between items-center text-sm">
                                            <span className="text-slate-300 flex items-center gap-2">
                                                <span className="w-1.5 h-1.5 bg-brand-500 rounded-full"></span>
                                                {cat.replace("_", " ")}
                                            </span>
                                            <span className="text-slate-500 font-medium">{count} items</span>
                                        </div>
                                    ))}
                                </div>
                            </div>
                        </div>
                    </div>

                    {/* Top Top Specified Brands */}
                    <div className="glass-panel p-6 rounded-3xl">
                        <h3 className="text-lg font-semibold text-white mb-6 flex items-center gap-2">
                            <Sofa className="w-5 h-5 text-orange-400" /> Most Specified Brands
                        </h3>

                        <div className="space-y-4">
                            {dossier.topBrands.length > 0 ? dossier.topBrands.map(([brand, count], idx) => (
                                <div key={idx} className="flex items-center justify-between p-3 rounded-xl bg-slate-900/50 hover:bg-white/5 transition-colors border border-transparent hover:border-white/5">
                                    <div className="flex items-center gap-3">
                                        <div className="w-8 h-8 rounded-full bg-slate-800 flex items-center justify-center text-xs font-bold text-slate-400">
                                            {idx + 1}
                                        </div>
                                        <span className="font-medium text-slate-200">{brand}</span>
                                    </div>
                                    <span className="text-sm font-bold text-orange-400 bg-orange-500/10 px-2 py-1 rounded-md">
                                        {count}x
                                    </span>
                                </div>
                            )) : (
                                <p className="text-sm text-slate-500 italic">No specific brands detected consistently. They likely use custom fabrication.</p>
                            )}
                        </div>
                    </div>

                </div>

                {/* Right Column: Projects Roster */}
                <div className="lg:col-span-2 space-y-6">
                    <h3 className="text-2xl font-semibold text-white mb-6">Analyzed Projects</h3>

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        {dossier.projects.map(p => (
                            <a href={p.source_url} target="_blank" rel="noreferrer" key={p.id} className="glass-panel p-5 rounded-2xl hover:-translate-y-1 transition-all group block">
                                <div className="flex justify-between items-start mb-3">
                                    <h4 className="font-bold text-white group-hover:text-brand-400 transition-colors line-clamp-2">
                                        {p.project_name}
                                    </h4>
                                    <ArrowUpRight className="w-4 h-4 text-slate-600 group-hover:text-brand-400 transition-colors shrink-0" />
                                </div>
                                <div className="flex flex-wrap gap-2 text-xs text-slate-400">
                                    {p.location_city && <span className="bg-slate-900 px-2 py-1 rounded">{p.location_city}</span>}
                                    {p.type && <span className="bg-slate-900 px-2 py-1 rounded capitalize">{p.type.replace("_", " ")}</span>}
                                </div>
                            </a>
                        ))}
                    </div>

                </div>

            </div>

        </div>
    )
}

function ArrowUpRight({ className }: any) {
    return (
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}>
            <path d="M7 17L17 7" />
            <path d="M7 7h10v10" />
        </svg>
    )
}
