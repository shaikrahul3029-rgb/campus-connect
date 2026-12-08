from . import db

PREF = {"announcement": "announcements", "assignment": "assignments", "exam": "exams",
        "timetable": "timetable", "result": "exams"}


def notify(iid, category, title, body="", link="", *, roles=("student",), branch_id=None, semester=None,
           section_id=None, member_id=None, urgent=False):
    """Insert one notification per matching active member, honouring their preferences."""
    pref = PREF.get(category, "announcements")
    db.q(f"""INSERT INTO notifications (institution_id, member_id, category, title, body, link)
             SELECT m.institution_id, m.id, $2, $3, $4, $5 FROM institution_members m JOIN users u ON u.id=m.user_id
             WHERE m.institution_id=$1 AND m.status='active' AND m.role = ANY(string_to_array($6, ','))
               AND ($7::bigint IS NULL OR m.branch_id=$7) AND ($8::int IS NULL OR m.semester=$8)
               AND ($9::bigint IS NULL OR m.section_id=$9) AND ($10::bigint IS NULL OR m.id=$10)
               AND ($11 OR (COALESCE((u.preferences->>'enabled')::boolean, true)
                            AND COALESCE((u.preferences->>'{pref}')::boolean, true)))""",
         iid, category, title[:200], body[:300], link, ",".join(roles), branch_id, semester, section_id, member_id, urgent)
