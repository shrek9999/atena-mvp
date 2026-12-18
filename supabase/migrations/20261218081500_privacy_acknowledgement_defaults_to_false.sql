-- ATENA privacy hardening: consent must be opt-in by default.
-- Profile creation explicitly stores true only after the API validates the user's acknowledgement.
ALTER TABLE public.atena_profiles
  ALTER COLUMN privacy_acknowledged SET DEFAULT false;
