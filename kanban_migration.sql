-- Add CRM Sales Pipeline fields to lead_opportunities

ALTER TABLE public.lead_opportunities
ADD COLUMN IF NOT EXISTS status TEXT DEFAULT 'new',
ADD COLUMN IF NOT EXISTS notes TEXT;

-- Create an optional index for faster querying by status
CREATE INDEX IF NOT EXISTS idx_leads_status ON public.lead_opportunities(status);
