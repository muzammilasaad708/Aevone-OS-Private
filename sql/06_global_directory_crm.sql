-- AEVONE Global Directory -> CRM bridge (additive, safe to run once)
alter table public.aevone_leads
  add column if not exists email text not null default '',
  add column if not exists phone text not null default '',
  add column if not exists socials text not null default '',
  add column if not exists directory_source_id text;

create unique index if not exists aevone_leads_directory_source_id_uq
  on public.aevone_leads (directory_source_id)
  where directory_source_id is not null and directory_source_id <> '';

create index if not exists aevone_leads_website_lower_idx
  on public.aevone_leads (lower(regexp_replace(website, '^https?://(www\\.)?', '', 'i')))
  where website <> '';

comment on column public.aevone_leads.directory_source_id is
  'Stable source identifier for imported directory records, e.g. OSM node:123456. Used for idempotent CRM imports.';
