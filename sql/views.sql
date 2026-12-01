-- Results logic. Rankings are calculated here, never stored.

CREATE OR REPLACE VIEW v_entry_total AS
SELECT b.*,
       (b.member_count >= b.min_size) AS is_eligible,
       (b.is_present AND b.member_count >= b.min_size AND NOT b.did_not_compete) AS rankable
FROM (
  SELECT e.id AS entry_id, e.competition_id, e.team_name, c.higher_wins, c.min_size,
         s.value AS total,
         (SELECT COUNT(*) FROM entry_members m WHERE m.entry_id = e.id) AS member_count,
         EXISTS (SELECT 1 FROM entry_members m
                 WHERE m.entry_id = e.id AND m.checked_in_at IS NOT NULL) AS is_present,
         e.did_not_compete
  FROM entries e
  JOIN competitions c ON c.id = e.competition_id
  LEFT JOIN scores s ON s.entry_id = e.id
) AS b;

CREATE OR REPLACE VIEW v_ranking AS
SELECT t.*, RANK() OVER (PARTITION BY t.competition_id
       ORDER BY CASE WHEN t.higher_wins THEN -t.total ELSE t.total END) AS entry_rank
FROM v_entry_total t
WHERE t.rankable AND t.total IS NOT NULL;
