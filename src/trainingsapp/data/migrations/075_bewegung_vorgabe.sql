-- Die Bewegung, die der Fokus zuerst zeigt (Ben, 30.11.2026, P236 b: „wie empfohlen“ — an der
-- Übung, nicht in der Reihenfolge der Medien; docs/plan_bewegung_uhr.md §2.3).
--
-- `exercise.bewegung`: leer = wie bisher die erste in der Reihenfolge (eigenes Bild vor denen
-- aus dem Paket), „keine“ = der Fokus zeigt keine Bewegung, sonst die Adresse (`uri`) eines
-- Mediums der Übung mit der Rolle „bewegung“ oder des eigenen Bildes. Reist im Paket als
-- `bewegung` (Nummer der Bewegung ab 1 oder `false`; `core.bewegungsbild.vorgabe_nummer`);
-- ein eigenes Bild bleibt auf dem Gerät. Im Drei-Wege-Abgleich ein eigenes Feld: Wer die
-- Vorgabe ändert, bekommt neue Bilder eines Updates trotzdem.
ALTER TABLE exercise ADD COLUMN bewegung TEXT NOT NULL DEFAULT '';
