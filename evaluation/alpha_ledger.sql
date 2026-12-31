-- Optional owner setup if the Alpha role does not have CREATE. Never run on production.
BEGIN;
DO $$
BEGIN
  IF current_database() <> 'ayurbiome_alpha_usage' THEN
    RAISE EXCEPTION 'Expected isolated Alpha database';
  END IF;
END $$;
CREATE TABLE IF NOT EXISTS public.ayurbiome_ai_usage (
  request_id text PRIMARY KEY, day_utc text NOT NULL, provider text NOT NULL,
  prompt_bytes integer NOT NULL, input_tokens integer, output_tokens integer
);
REVOKE ALL ON public.ayurbiome_ai_usage FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO ayurbiome_alpha_user;
GRANT SELECT, INSERT, UPDATE(input_tokens, output_tokens)
  ON public.ayurbiome_ai_usage TO ayurbiome_alpha_user;
COMMIT;
