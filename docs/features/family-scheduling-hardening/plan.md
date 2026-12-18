# Plan: family scheduling hardening

Branch: `feature/family-scheduling-hardening`, from `develop`.

1. Engine: sibling check, whole-moment end check, overnight blocks, no past
   alternatives. Checks in `tests/test_rule_engine.py` (`TestFamilyScheduleEdges`),
   each one failing on the old engine.
2. Service: past-time refusal, siblings, superseding older cards, re-check on
   tap, refusal to approve a passed time. Checks in
   `tests/test_family_scheduling.py`.
3. Copy: `reasons.sibling_overlap` in en, es, hi and ar.
4. Docs: this folder, the reason code list in `THREE_PERSONA_SCHEDULING.md`,
   `CHANGELOG.md` under Unreleased, `WHATS_NEW.md`.
5. Release (version bump, tag, develop to master) stays with the owner.
