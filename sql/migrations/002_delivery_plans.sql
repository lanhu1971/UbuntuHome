BEGIN;

CREATE TABLE public.delivery_plans (
    plan_id uuid PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    plan jsonb NOT NULL,
    CONSTRAINT delivery_plans_document_check CHECK (
        plan @> '{"schema_version": 1, "input_source": "independent"}'::jsonb
        AND (plan->>'plan_id') IS NOT DISTINCT FROM plan_id::text
    )
);

COMMIT;
