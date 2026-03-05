-- ================================================================
-- Renderus 3D Visualization Leads — Supabase Schema
-- Run this in Supabase SQL Editor to create all tables
-- ================================================================

-- Enable UUID generation
create extension if not exists "pgcrypto";

-- Drop old interior design B2B tables if they exist
drop table if exists lead_opportunities cascade;
drop table if exists detections cascade;
drop table if exists projects cascade;
drop table if exists batch_runs cascade;

-- ── 1. Batch Runs ─────────────────────────────────────────────────────────────
-- One row per analysis JSON batch

create table if not exists batch_runs (
  id              uuid primary key default gen_random_uuid(),
  batch_key       text unique not null,  -- e.g. "2026_batch_001"
  year            int,
  batch_num       int,
  source_file     text,                  -- filename of the analysis JSON
  uploaded_at     timestamptz default now(),
  total_projects  int,
  token_usage     jsonb                   -- full cost breakdown
);

-- ── 2. Visualization Leads ───────────────────────────────────────────────────
-- One row per project/lead extracted

create table if not exists visualization_leads (
  id                      uuid primary key default gen_random_uuid(),
  batch_run_id            uuid references batch_runs(id) on delete cascade,
  project_id              text not null,       -- "P1", "P2", "P3"
  batch_key               text not null,       -- denormalized
  
  -- Metadata
  architecture_studio     text not null,
  location_city           text,
  project_name            text,
  project_status          text,                -- concept, under_construction, completed
  visuals_type            text,                -- render, photograph, sketch
  source_url              text,
  
  -- 3D Lead Analysis
  render_quality_score    int,                 -- 1-10
  suspected_software      text,
  critique                text,
  pitch_angle             text,
  
  -- CRM Kanban State
  status                  text default 'new',  -- new, contacted, in_progress, won, lost

  created_at              timestamptz default now(),

  unique (batch_key, project_id)
);

-- ── Indexes for common queries ─────────────────────────────────────────────────
create index if not exists idx_visleads_studio    on visualization_leads(architecture_studio);
create index if not exists idx_visleads_status    on visualization_leads(status);
create index if not exists idx_visleads_score     on visualization_leads(render_quality_score);
create index if not exists idx_visleads_pstatus   on visualization_leads(project_status);
