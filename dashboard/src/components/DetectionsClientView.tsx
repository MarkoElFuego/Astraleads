"use client"

import { useState } from "react"
import { Search, Filter, Image as ImageIcon } from "lucide-react"

export default function DetectionsClientView({ initialDetections, projectsMap }: any) {
    const [searchTerm, setSearchTerm] = useState("")
    const [categoryFilter, setCategoryFilter] = useState("All")

    // Filter logic
    const filtered = initialDetections.filter((det: any) => {
        const matchesSearch =
            det.product_name?.toLowerCase().includes(searchTerm.toLowerCase()) ||
            det.brand?.toLowerCase().includes(searchTerm.toLowerCase()) ||
            det.material?.toLowerCase().includes(searchTerm.toLowerCase())

        const matchesCategory = categoryFilter === "All" || det.category === categoryFilter

        return matchesSearch && matchesCategory
    })

    // Group categories for the dropdown
    const categories = ["All", ...Array.from(new Set(initialDetections.map((d: any) => d.category)) as Set<string>)]

    return (
        <div className="flex flex-col h-full space-y-6">

            {/* Filters Bar */}
            <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 bg-slate-900/50 p-4 rounded-2xl border border-white/5">
                <div className="relative w-full md:w-96">
                    <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
                    <input
                        type="text"
                        placeholder="Search products, brands, materials..."
                        value={searchTerm}
                        onChange={(e) => setSearchTerm(e.target.value)}
                        className="w-full bg-slate-950 border border-white/10 rounded-xl py-2 pl-10 pr-4 text-sm text-white focus:outline-none focus:border-blue-500 transition-colors"
                    />
                </div>

                <div className="flex items-center gap-3 w-full md:w-auto">
                    <div className="flex items-center gap-2 text-sm text-slate-400 bg-slate-950 border border-white/10 rounded-xl px-3 py-2">
                        <Filter className="w-4 h-4" />
                        <select
                            value={categoryFilter}
                            onChange={(e) => setCategoryFilter(e.target.value)}
                            className="bg-transparent text-slate-200 focus:outline-none appearance-none cursor-pointer w-32"
                        >
                            {categories.map(c => (
                                <option key={c} value={c}>
                                    {c === "All" ? "All Categories" : c.replace("_", " ")}
                                </option>
                            ))}
                        </select>
                    </div>
                </div>
            </div>

            {/* Table */}
            <div className="bg-slate-900/40 border border-white/5 rounded-2xl overflow-hidden flex-1 flex flex-col">
                <div className="overflow-x-auto h-full">
                    <table className="w-full text-left border-collapse">
                        <thead className="sticky top-0 bg-slate-950 z-10 shadow-md">
                            <tr className="border-b border-white/5 text-slate-400 text-xs uppercase tracking-wider">
                                <th className="p-4 font-medium">Product Name</th>
                                <th className="p-4 font-medium">Category</th>
                                <th className="p-4 font-medium">Material / Finish</th>
                                <th className="p-4 font-medium">Project Source</th>
                                <th className="p-4 font-medium text-right">Confidence</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-white/5">
                            {filtered.length === 0 ? (
                                <tr>
                                    <td colSpan={5} className="p-8 text-center text-slate-500">
                                        No products found matching your search.
                                    </td>
                                </tr>
                            ) : (
                                filtered.map((det: any) => {
                                    const project = projectsMap[det.project_id]
                                    return (
                                        <tr key={det.id} className="hover:bg-white/[0.02] transition-colors group">
                                            <td className="p-4">
                                                <div className="flex items-center gap-3">
                                                    <div className="w-8 h-8 rounded-lg bg-slate-800 flex items-center justify-center border border-white/5 shrink-0">
                                                        <ImageIcon className="w-4 h-4 text-slate-500 group-hover:text-blue-400 transition-colors" />
                                                    </div>
                                                    <div>
                                                        <p className="font-medium text-slate-200">{det.product_name}</p>
                                                        {det.brand ? (
                                                            <p className="text-xs text-brand-400 mt-0.5">{det.brand}</p>
                                                        ) : (
                                                            <p className="text-xs text-slate-500 mt-0.5">Custom / Unknown Brand</p>
                                                        )}
                                                    </div>
                                                </div>
                                            </td>
                                            <td className="p-4">
                                                <span className="px-2.5 py-1 rounded-md text-xs font-medium bg-slate-800 text-slate-300 border border-white/5 whitespace-nowrap">
                                                    {det.category.replace("_", " ")}
                                                </span>
                                            </td>
                                            <td className="p-4 text-sm text-slate-400">
                                                <p className="line-clamp-1">{det.material || "N/A"}</p>
                                                <p className="text-xs text-slate-500 mt-0.5 line-clamp-1">{det.finish}</p>
                                            </td>
                                            <td className="p-4 text-sm">
                                                <a href={project?.source_url} target="_blank" rel="noreferrer" className="text-slate-300 hover:text-brand-400 font-medium line-clamp-1">
                                                    {project?.project_name || "Unknown Project"}
                                                </a>
                                                <p className="text-xs text-slate-500 mt-0.5 line-clamp-1">{project?.architecture_studio}</p>
                                            </td>
                                            <td className="p-4 text-right">
                                                <div className="flex items-center justify-end gap-2">
                                                    <div className="w-16 h-1.5 bg-slate-800 rounded-full overflow-hidden">
                                                        <div
                                                            className={`h-full ${det.confidence > 85 ? 'bg-emerald-500' : det.confidence > 70 ? 'bg-blue-500' : 'bg-orange-500'}`}
                                                            style={{ width: `${det.confidence}%` }}
                                                        />
                                                    </div>
                                                    <span className="text-xs font-medium text-slate-400 w-8">{det.confidence}%</span>
                                                </div>
                                            </td>
                                        </tr>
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
