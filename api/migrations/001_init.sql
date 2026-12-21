-- Flatmate Finder: initial schema
create extension if not exists postgis;
create extension if not exists pgcrypto;

create table cities (
  id serial primary key,
  name text not null,
  state text not null,
  tier smallint not null default 3 check (tier between 1 and 3),
  is_focus boolean not null default false,
  lat double precision,
  lng double precision,
  centre geography(point, 4326)
    generated always as (case when lat is null or lng is null then null
      else st_setsrid(st_makepoint(lng, lat), 4326)::geography end) stored,
  unique (name, state)
);
create index cities_name_idx on cities (lower(name));

create table users (
  id uuid primary key default gen_random_uuid(),
  phone text unique not null,
  name text,
  gender text check (gender in ('male', 'female', 'other')),
  lifestyle jsonb not null default '{}',
  is_verified boolean not null default false,
  is_admin boolean not null default false,
  is_blocked boolean not null default false,
  created_at timestamptz not null default now()
);

create table otp_codes (
  phone text primary key,
  code_hash text not null,
  attempts smallint not null default 0,
  expires_at timestamptz not null
);

create table listings (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references users(id),
  city_id int not null references cities(id),
  locality text not null,
  pincode char(6),
  lat double precision,
  lng double precision,
  location geography(point, 4326)
    generated always as (case when lat is null or lng is null then null
      else st_setsrid(st_makepoint(lng, lat), 4326)::geography end) stored,
  flat_type text not null check (flat_type in ('1BHK', '2BHK', '3BHK', '4BHK', '5BHK+')),
  spots_total smallint not null check (spots_total between 1 and 3),
  spots_free smallint not null check (spots_free between 0 and 3),
  gender_pref text not null check (gender_pref in ('male', 'female', 'any')),
  room_type text not null check (room_type in ('private', 'sharing')),
  rent_per_person int not null check (rent_per_person between 500 and 500000),
  deposit int check (deposit >= 0),
  available_from date,
  occupation_pref text not null default 'any' check (occupation_pref in ('working', 'student', 'any')),
  food_pref text not null default 'any' check (food_pref in ('any', 'veg', 'nonveg_ok')),
  amenities text[] not null default '{}',
  description text,
  contact_name text not null,
  contact_phone text not null,
  status text not null default 'active'
    check (status in ('active', 'filled', 'expired', 'removed', 'pending_review')),
  boosted_until timestamptz,
  views int not null default 0,
  expires_at timestamptz not null default now() + interval '30 days',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  check (spots_free <= spots_total)
);
create index listings_location_idx on listings using gist (location);
create index listings_search_idx on listings (city_id, status, gender_pref, rent_per_person);
create index listings_owner_idx on listings (owner_id);

create table listing_photos (
  id uuid primary key default gen_random_uuid(),
  listing_id uuid not null references listings(id) on delete cascade,
  path text not null,
  position smallint not null default 0
);

create table plans (
  id text primary key,
  kind text not null check (kind in ('subscription', 'boost', 'unlock')),
  tier smallint not null check (tier between 1 and 3),
  name text not null,
  price_paise int not null,
  period_days int not null,
  razorpay_plan_id text
);

create table subscriptions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references users(id),
  plan_id text not null references plans(id),
  provider_ref text unique,
  status text not null check (status in ('created', 'active', 'halted', 'cancelled', 'expired')),
  current_period_end timestamptz,
  created_at timestamptz not null default now()
);
create index subscriptions_user_idx on subscriptions (user_id, status);

create table payments (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references users(id),
  plan_id text not null references plans(id),
  listing_id uuid references listings(id),
  provider_order_id text unique,
  provider_payment_id text unique,
  amount_paise int not null,
  status text not null check (status in ('created', 'paid', 'failed', 'refunded')),
  created_at timestamptz not null default now()
);

create table contact_unlocks (
  user_id uuid not null references users(id),
  listing_id uuid not null references listings(id) on delete cascade,
  paid boolean not null default false,
  created_at timestamptz not null default now(),
  primary key (user_id, listing_id)
);

create table conversations (
  id uuid primary key default gen_random_uuid(),
  listing_id uuid not null references listings(id) on delete cascade,
  seeker_id uuid not null references users(id),
  owner_id uuid not null references users(id),
  created_at timestamptz not null default now(),
  unique (listing_id, seeker_id)
);

create table messages (
  id bigserial primary key,
  conversation_id uuid not null references conversations(id) on delete cascade,
  sender_id uuid not null references users(id),
  body text not null check (length(body) between 1 and 2000),
  created_at timestamptz not null default now()
);

create table city_alerts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references users(id),
  city_id int not null references cities(id),
  filters jsonb not null default '{}',
  created_at timestamptz not null default now(),
  unique (user_id, city_id)
);

create table reports (
  id uuid primary key default gen_random_uuid(),
  reporter_id uuid not null references users(id),
  listing_id uuid references listings(id) on delete set null,
  reported_user_id uuid references users(id),
  reason text not null,
  status text not null default 'open' check (status in ('open', 'actioned', 'dismissed')),
  created_at timestamptz not null default now()
);
