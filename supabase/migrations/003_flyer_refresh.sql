-- Additive: existing list tokens, tombstones and close protection remain unchanged.
begin;
create or replace function public.apply_list_operation(p_list_id uuid, p_token text, p_operation jsonb)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  current_list spesa_private.lists%rowtype;
  operation_id uuid;
  item_id uuid;
  operation_kind text;
  operation_data jsonb;
  item jsonb;
begin
  -- Un lock per lista serializza modifiche concorrenti senza perdere altri prodotti.
  select * into current_list from spesa_private.lists where id = p_list_id for update;
  if not found or p_token is null or p_token !~ '^[0-9a-f]{64}$' or current_list.token_hash is distinct from pg_catalog.sha256(pg_catalog.convert_to(p_token, 'UTF8')) then
    raise exception 'Access denied' using errcode = '42501';
  end if;
  if p_operation is null or pg_catalog.octet_length(p_operation::text) > 4096 then
    raise exception 'Invalid operation' using errcode = '22023';
  end if;
  operation_id := (p_operation->>'op_id')::uuid;
  item_id := (p_operation->>'item_id')::uuid;
  operation_kind := p_operation->>'kind';
  operation_data := p_operation->'data';
  if operation_id is null or item_id is null or operation_kind is null or operation_kind not in ('add','check','delete','store') or operation_data is null or pg_catalog.jsonb_typeof(operation_data) <> 'object' then
    raise exception 'Invalid operation' using errcode = '22023';
  end if;
  if exists(select 1 from spesa_private.operations where list_id = p_list_id and op_id = operation_id) then
    return public.read_shared_list(p_list_id, p_token);
  end if;
  if current_list.closed_receipt is not null then
    raise exception 'List is closed' using errcode = '55000';
  end if;
  item := current_list.items->item_id::text;
  if operation_kind = 'add' then
    if operation_data->>'name' is null or length(trim(operation_data->>'name')) not between 1 and 160
      or length(coalesce(operation_data->>'quantity','')) > 40 or length(coalesce(operation_data->>'note','')) > 500 then
      raise exception 'Invalid product' using errcode = '22023';
    end if;
    if operation_data->>'price' is not null and ((operation_data->>'price')::numeric < 0 or (operation_data->>'price')::numeric > 10000) then
      raise exception 'Invalid price' using errcode = '22023';
    end if;
    if length(coalesce(operation_data->>'store_id','')) > 80 or length(coalesce(operation_data->>'offer_id','')) > 128
      or length(coalesce(operation_data->>'conditions','')) > 2000
      or (operation_data->>'valid_until' is not null and operation_data->>'valid_until' !~ '^\d{4}-\d{2}-\d{2}$') then
      raise exception 'Invalid offer snapshot' using errcode = '22023';
    end if;
    if item is null then
      if (select count(*) from pg_catalog.jsonb_object_keys(current_list.items)) >= 5000 then
        raise exception 'List capacity reached' using errcode = '22023';
      end if;
      item := pg_catalog.jsonb_build_object('id', item_id, 'name', trim(operation_data->>'name'), 'quantity', coalesce(operation_data->>'quantity',''),
        'note', coalesce(operation_data->>'note',''), 'price', (operation_data->>'price')::numeric, 'checked', false, 'deleted', false,
        'store_id', operation_data->>'store_id', 'offer_id', operation_data->>'offer_id', 'valid_from', operation_data->>'valid_from', 'valid_until', operation_data->>'valid_until', 'conditions', operation_data->>'conditions',
        'created_at', coalesce((operation_data->>'created_at')::timestamptz, now()));
    end if;
  elsif operation_kind = 'check' then
    if pg_catalog.jsonb_typeof(operation_data->'checked') is distinct from 'boolean' then
      raise exception 'Invalid check' using errcode = '22023';
    end if;
    if item is not null and not (item->>'deleted')::boolean then
      item := item || pg_catalog.jsonb_build_object('checked', operation_data->'checked');
    end if;
  elsif operation_kind = 'store' then
    if operation_data->>'store_id' is not null and operation_data->>'store_id' not in ('ipertriscount-17','conad-010154') then
      raise exception 'Invalid store' using errcode = '22023';
    end if;
    if item is not null and not (item->>'deleted')::boolean then
      item := item || pg_catalog.jsonb_build_object('store_id',operation_data->>'store_id','offer_id',null,'price',null,'valid_from',null,'valid_until',null,'conditions',null,'note','');
    end if;
  elsif operation_kind = 'delete' and item is not null then
    item := item || '{"deleted":true}'::jsonb;
  end if;
  if item is not null then
    update spesa_private.lists set items = pg_catalog.jsonb_set(items, array[item_id::text], item) where id = p_list_id;
  end if;
  insert into spesa_private.operations(list_id, op_id) values(p_list_id, operation_id);
  return public.read_shared_list(p_list_id, p_token);
end;
$$;


grant execute on function public.apply_list_operation(uuid,text,jsonb) to authenticated;

create or replace function public.shopping_offer_schema_version()
returns integer language sql immutable set search_path = '' as $$ select 3; $$;
revoke all on function public.shopping_offer_schema_version() from public;
grant execute on function public.shopping_offer_schema_version() to anon,authenticated;

create table if not exists spesa_private.flyer_refresh (
 id uuid primary key, requested_at timestamptz not null default now(),
 user_id uuid not null, status text not null default 'REQUESTED', run_id bigint
);
alter table spesa_private.flyer_refresh enable row level security;
revoke all on spesa_private.flyer_refresh from public, anon, authenticated;
create or replace function public.flyer_refresh_claim(p_user uuid,p_cooldown integer default 600)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare r spesa_private.flyer_refresh%rowtype;
begin
 perform pg_catalog.pg_advisory_xact_lock(76130945);
 select * into r from spesa_private.flyer_refresh where requested_at > now()-interval '35 minutes'
 and status in ('REQUESTED','QUEUED','RUNNING','PUBLISHING','UNKNOWN') order by requested_at desc limit 1;
 if found then return to_jsonb(r)||'{"reused":true}'::jsonb; end if;
 select * into r from spesa_private.flyer_refresh where requested_at > now()-pg_catalog.make_interval(secs=>greatest(60,least(3600,p_cooldown))) order by requested_at desc limit 1;
 if found then return to_jsonb(r)||'{"reused":true}'::jsonb; end if;
 insert into spesa_private.flyer_refresh(id,user_id) values(gen_random_uuid(),p_user) returning * into r;
 delete from spesa_private.flyer_refresh where requested_at < now()-interval '30 days';
 return to_jsonb(r)||'{"reused":false}'::jsonb;
end; $$;
create or replace function public.flyer_refresh_state(p_id uuid,p_status text default null,p_run bigint default null)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare r spesa_private.flyer_refresh%rowtype;
begin
 if p_status is not null then
  if p_status not in ('REQUESTED','QUEUED','RUNNING','PUBLISHING','SUCCEEDED','NO_CHANGES','PARTIAL_SUCCESS','FAILED','CANCELLED','TIMED_OUT','UNKNOWN') then raise exception 'Invalid status'; end if;
  update spesa_private.flyer_refresh set status=p_status,run_id=coalesce(p_run,run_id) where id=p_id;
 end if;
 select * into r from spesa_private.flyer_refresh where id=p_id;
 return to_jsonb(r);
end; $$;
revoke all on function public.flyer_refresh_claim(uuid,integer) from public,anon,authenticated;
revoke all on function public.flyer_refresh_state(uuid,text,bigint) from public,anon,authenticated;
grant execute on function public.flyer_refresh_claim(uuid,integer) to service_role;
grant execute on function public.flyer_refresh_state(uuid,text,bigint) to service_role;
commit;
