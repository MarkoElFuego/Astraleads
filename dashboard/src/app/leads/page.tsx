import { supabase } from "@/lib/supabase"
import LeadsClientView from "@/components/LeadsClientView"
import { Target } from "lucide-react"

async function getLeadsData() {
    const { data: leads, error: lErr } = await supabase
        .from("visualization_leads")
        .select("*")
        .order("created_at", { ascending: false })

    if (lErr) {
        console.error("Error fetching data:", lErr)
        return { leads: [] }
    }

    return { leads }
}

export default async function LeadsPage() {
    const { leads } = await getLeadsData()

    return (
        <div className="h-screen bg-slate-950 flex flex-col p-6 md:p-8">

            {/* Header */}
            <header className="mb-6 shrink-0">
                <h1 className="text-3xl font-bold tracking-tight text-white flex items-center gap-3">
                    <div className="p-2 bg-brand-500/10 rounded-xl border border-brand-500/20">
                        <Target className="w-6 h-6 text-brand-400" />
                    </div>
                    B2B Lead Opportunities
                </h1>
                <p className="text-slate-400 mt-2">
                    {leads?.length || 0} qualified leads extracted from architectural analysis.
                </p>
            </header>

            {/* Main CRM Table Workspace */}
            <main className="flex-1 min-h-0">
                <LeadsClientView initialLeads={leads || []} />
            </main>

        </div>
    )
}
