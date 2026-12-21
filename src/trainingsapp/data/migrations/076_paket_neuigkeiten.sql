-- Was ein installiertes Paket zu seiner Version sagt (Ben, 21.12.2026, P249: Neuigkeiten auf
-- der Startseite; docs/plan_tutorials.md §2).
--
-- `package.news`: der Text `neuigkeiten` aus dem Kopf der zuletzt eingespielten Datei. Bisher
-- merkte die App nur, was die Quelle zu einem *verfügbaren* Update sagt (`available_news`,
-- Migration 017) — nach dem Einspielen war der Text weg. Die Startseite zeigt ihn einmal, je
-- Paket und Version (`core/neuigkeiten.py`); weggeklickt wird über die Einstellung
-- `neuigkeiten_weg`, nicht hier. Leer bei allem, was vor dieser Migration installiert wurde.
ALTER TABLE package ADD COLUMN news TEXT;
