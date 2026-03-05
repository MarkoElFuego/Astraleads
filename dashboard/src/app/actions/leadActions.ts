"use server"

import { supabase } from "@/lib/supabase"
import { revalidatePath } from "next/cache"

export async function updateLeadStatus(id: string, status: string) {
    const { error } = await supabase
        .from("visualization_leads")
        .update({ status })
        .eq("id", id)

    if (error) {
        console.error("Failed to update status:", error)
        return { success: false, error: error.message }
    }

    revalidatePath("/leads")
    return { success: true }
}

export async function updateLeadNotes(id: string, notes: string) {
    const { error } = await supabase
        .from("visualization_leads")
        .update({ notes })
        .eq("id", id)

    if (error) {
        console.error("Failed to update notes:", error)
        return { success: false, error: error.message }
    }

    revalidatePath("/leads")
    return { success: true }
}
