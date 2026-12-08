-- Campus Connect schema (PostgreSQL 15+). Every institution record carries institution_id,
-- and composite foreign keys stop a row from pointing at another institution's data.
CREATE TABLE IF NOT EXISTS institutions (
  id BIGSERIAL PRIMARY KEY, name TEXT NOT NULL, slug TEXT NOT NULL UNIQUE,
  institution_type TEXT NOT NULL DEFAULT 'college', address TEXT NOT NULL, description TEXT,
  contact_email TEXT, contact_phone TEXT, academic_year TEXT NOT NULL,
  timezone TEXT NOT NULL DEFAULT 'Asia/Kolkata', logo_file_id BIGINT,
  student_code TEXT NOT NULL UNIQUE, faculty_code TEXT NOT NULL UNIQUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now());

CREATE TABLE IF NOT EXISTS users (
  id BIGSERIAL PRIMARY KEY, full_name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, phone TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL, avatar_file_id BIGINT, theme TEXT NOT NULL DEFAULT 'system',
  preferences JSONB NOT NULL DEFAULT '{}', created_at TIMESTAMPTZ NOT NULL DEFAULT now());

CREATE TABLE IF NOT EXISTS departments (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  name TEXT NOT NULL, code TEXT, UNIQUE (institution_id, id), UNIQUE (institution_id, name));
CREATE TABLE IF NOT EXISTS branches (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  department_id BIGINT NOT NULL, name TEXT NOT NULL, code TEXT,
  UNIQUE (institution_id, id), UNIQUE (institution_id, name),
  FOREIGN KEY (institution_id, department_id) REFERENCES departments (institution_id, id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS sections (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  branch_id BIGINT NOT NULL, name TEXT NOT NULL, UNIQUE (institution_id, id), UNIQUE (branch_id, name),
  FOREIGN KEY (institution_id, branch_id) REFERENCES branches (institution_id, id) ON DELETE CASCADE);

CREATE TABLE IF NOT EXISTS institution_members (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  user_id BIGINT NOT NULL UNIQUE REFERENCES users ON DELETE CASCADE,
  role TEXT NOT NULL CHECK (role IN ('student','faculty','admin')),
  status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','pending','disabled')),
  permissions JSONB NOT NULL DEFAULT '[]', person_code TEXT NOT NULL, branch_id BIGINT, section_id BIGINT,
  year INT CHECK (year BETWEEN 1 AND 12), semester INT CHECK (semester BETWEEN 1 AND 12),
  UNIQUE (institution_id, id), UNIQUE (institution_id, person_code),
  FOREIGN KEY (institution_id, branch_id) REFERENCES branches (institution_id, id) ON DELETE SET NULL (branch_id),
  FOREIGN KEY (institution_id, section_id) REFERENCES sections (institution_id, id) ON DELETE SET NULL (section_id));

CREATE TABLE IF NOT EXISTS files (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  owner_member_id BIGINT NOT NULL, purpose TEXT NOT NULL, original_name TEXT NOT NULL, mime TEXT NOT NULL,
  size INT NOT NULL, stored_name TEXT NOT NULL UNIQUE, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (institution_id, id),
  FOREIGN KEY (institution_id, owner_member_id) REFERENCES institution_members (institution_id, id) ON DELETE CASCADE);

CREATE TABLE IF NOT EXISTS subjects (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  branch_id BIGINT NOT NULL, semester INT NOT NULL CHECK (semester BETWEEN 1 AND 12), name TEXT NOT NULL, code TEXT NOT NULL,
  UNIQUE (institution_id, id), UNIQUE (branch_id, code),
  FOREIGN KEY (institution_id, branch_id) REFERENCES branches (institution_id, id) ON DELETE CASCADE);

CREATE TABLE IF NOT EXISTS rooms (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  room_number TEXT NOT NULL, name TEXT NOT NULL, building TEXT NOT NULL, floor INT NOT NULL, department_id BIGINT,
  category TEXT NOT NULL, description TEXT, facilities TEXT, opening_hours TEXT,
  map_x NUMERIC CHECK (map_x BETWEEN 0 AND 100), map_y NUMERIC CHECK (map_y BETWEEN 0 AND 100),
  UNIQUE (institution_id, id), UNIQUE (institution_id, building, room_number),
  FOREIGN KEY (institution_id, department_id) REFERENCES departments (institution_id, id) ON DELETE SET NULL (department_id));
CREATE TABLE IF NOT EXISTS campus_maps (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  title TEXT NOT NULL, file_id BIGINT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (institution_id, id), FOREIGN KEY (institution_id, file_id) REFERENCES files (institution_id, id));

CREATE TABLE IF NOT EXISTS timetables (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  title TEXT NOT NULL, branch_id BIGINT NOT NULL, semester INT NOT NULL, section_id BIGINT,
  published BOOLEAN NOT NULL DEFAULT false, UNIQUE (institution_id, id),
  FOREIGN KEY (institution_id, branch_id) REFERENCES branches (institution_id, id) ON DELETE CASCADE,
  FOREIGN KEY (institution_id, section_id) REFERENCES sections (institution_id, id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS timetable_entries (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  timetable_id BIGINT NOT NULL, day INT NOT NULL CHECK (day BETWEEN 1 AND 7), start_time TIME NOT NULL, end_time TIME NOT NULL,
  subject_id BIGINT, faculty_member_id BIGINT, room_id BIGINT, is_break BOOLEAN NOT NULL DEFAULT false, label TEXT,
  CHECK (end_time > start_time), UNIQUE (institution_id, id),
  FOREIGN KEY (institution_id, timetable_id) REFERENCES timetables (institution_id, id) ON DELETE CASCADE,
  FOREIGN KEY (institution_id, subject_id) REFERENCES subjects (institution_id, id) ON DELETE CASCADE,
  FOREIGN KEY (institution_id, faculty_member_id) REFERENCES institution_members (institution_id, id) ON DELETE SET NULL (faculty_member_id),
  FOREIGN KEY (institution_id, room_id) REFERENCES rooms (institution_id, id) ON DELETE SET NULL (room_id));

CREATE TABLE IF NOT EXISTS examinations (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  name TEXT NOT NULL, exam_type TEXT NOT NULL CHECK (exam_type IN ('internal','semester','practical')),
  branch_id BIGINT NOT NULL, semester INT NOT NULL, instructions TEXT, published BOOLEAN NOT NULL DEFAULT false,
  UNIQUE (institution_id, id), FOREIGN KEY (institution_id, branch_id) REFERENCES branches (institution_id, id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS exam_subjects (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  examination_id BIGINT NOT NULL, subject_id BIGINT NOT NULL, exam_date DATE NOT NULL,
  start_time TIME NOT NULL, end_time TIME NOT NULL, room_id BIGINT, max_marks NUMERIC NOT NULL CHECK (max_marks > 0),
  CHECK (end_time > start_time), UNIQUE (institution_id, id), UNIQUE (examination_id, subject_id),
  FOREIGN KEY (institution_id, examination_id) REFERENCES examinations (institution_id, id) ON DELETE CASCADE,
  FOREIGN KEY (institution_id, subject_id) REFERENCES subjects (institution_id, id) ON DELETE CASCADE,
  FOREIGN KEY (institution_id, room_id) REFERENCES rooms (institution_id, id) ON DELETE SET NULL (room_id));
CREATE TABLE IF NOT EXISTS results (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  exam_subject_id BIGINT NOT NULL, student_member_id BIGINT NOT NULL, marks NUMERIC NOT NULL CHECK (marks >= 0),
  remarks TEXT, published BOOLEAN NOT NULL DEFAULT false, UNIQUE (institution_id, id), UNIQUE (exam_subject_id, student_member_id),
  FOREIGN KEY (institution_id, exam_subject_id) REFERENCES exam_subjects (institution_id, id) ON DELETE CASCADE,
  FOREIGN KEY (institution_id, student_member_id) REFERENCES institution_members (institution_id, id) ON DELETE CASCADE);

CREATE TABLE IF NOT EXISTS syllabus (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  subject_id BIGINT NOT NULL, title TEXT NOT NULL, file_id BIGINT NOT NULL, downloadable BOOLEAN NOT NULL DEFAULT true,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(), UNIQUE (institution_id, id),
  FOREIGN KEY (institution_id, subject_id) REFERENCES subjects (institution_id, id) ON DELETE CASCADE,
  FOREIGN KEY (institution_id, file_id) REFERENCES files (institution_id, id));
CREATE TABLE IF NOT EXISTS study_materials (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  subject_id BIGINT NOT NULL, title TEXT NOT NULL, kind TEXT NOT NULL, description TEXT, file_id BIGINT NOT NULL,
  downloadable BOOLEAN NOT NULL DEFAULT true, created_at TIMESTAMPTZ NOT NULL DEFAULT now(), UNIQUE (institution_id, id),
  FOREIGN KEY (institution_id, subject_id) REFERENCES subjects (institution_id, id) ON DELETE CASCADE,
  FOREIGN KEY (institution_id, file_id) REFERENCES files (institution_id, id));

CREATE TABLE IF NOT EXISTS assignments (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  title TEXT NOT NULL, description TEXT NOT NULL, subject_id BIGINT, branch_id BIGINT NOT NULL, semester INT NOT NULL,
  section_id BIGINT, due_at TIMESTAMPTZ NOT NULL, max_marks NUMERIC NOT NULL CHECK (max_marks > 0), file_id BIGINT,
  published BOOLEAN NOT NULL DEFAULT false, created_at TIMESTAMPTZ NOT NULL DEFAULT now(), UNIQUE (institution_id, id),
  FOREIGN KEY (institution_id, subject_id) REFERENCES subjects (institution_id, id) ON DELETE SET NULL (subject_id),
  FOREIGN KEY (institution_id, branch_id) REFERENCES branches (institution_id, id) ON DELETE CASCADE,
  FOREIGN KEY (institution_id, section_id) REFERENCES sections (institution_id, id) ON DELETE CASCADE,
  FOREIGN KEY (institution_id, file_id) REFERENCES files (institution_id, id));
CREATE TABLE IF NOT EXISTS assignment_submissions (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  assignment_id BIGINT NOT NULL, student_member_id BIGINT NOT NULL, file_id BIGINT, note TEXT,
  submitted_at TIMESTAMPTZ NOT NULL DEFAULT now(), marks NUMERIC CHECK (marks >= 0), feedback TEXT,
  UNIQUE (institution_id, id), UNIQUE (assignment_id, student_member_id),
  FOREIGN KEY (institution_id, assignment_id) REFERENCES assignments (institution_id, id) ON DELETE CASCADE,
  FOREIGN KEY (institution_id, student_member_id) REFERENCES institution_members (institution_id, id) ON DELETE CASCADE,
  FOREIGN KEY (institution_id, file_id) REFERENCES files (institution_id, id));

CREATE TABLE IF NOT EXISTS announcements (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  title TEXT NOT NULL, description TEXT NOT NULL, category TEXT NOT NULL, priority TEXT NOT NULL DEFAULT 'normal',
  audience TEXT NOT NULL DEFAULT 'all' CHECK (audience IN ('all','students','faculty')), branch_id BIGINT, semester INT,
  file_id BIGINT, publish_at TIMESTAMPTZ NOT NULL DEFAULT now(), published BOOLEAN NOT NULL DEFAULT false,
  UNIQUE (institution_id, id),
  FOREIGN KEY (institution_id, branch_id) REFERENCES branches (institution_id, id) ON DELETE CASCADE,
  FOREIGN KEY (institution_id, file_id) REFERENCES files (institution_id, id));
CREATE TABLE IF NOT EXISTS events (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  title TEXT NOT NULL, description TEXT, location TEXT, starts_at TIMESTAMPTZ NOT NULL, ends_at TIMESTAMPTZ,
  UNIQUE (institution_id, id));
CREATE TABLE IF NOT EXISTS notifications (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  member_id BIGINT NOT NULL, category TEXT NOT NULL, title TEXT NOT NULL, body TEXT, link TEXT,
  read_at TIMESTAMPTZ, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  FOREIGN KEY (institution_id, member_id) REFERENCES institution_members (institution_id, id) ON DELETE CASCADE);

CREATE TABLE IF NOT EXISTS coding_problems (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  title TEXT NOT NULL, language TEXT NOT NULL, difficulty TEXT NOT NULL, kind TEXT NOT NULL CHECK (kind IN ('mcq','code')),
  statement TEXT NOT NULL, options TEXT, correct_option INT, sample_input TEXT, expected_output TEXT,
  points INT NOT NULL DEFAULT 10 CHECK (points > 0), UNIQUE (institution_id, id));
CREATE TABLE IF NOT EXISTS coding_submissions (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  problem_id BIGINT NOT NULL, student_member_id BIGINT NOT NULL, answer TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('accepted','wrong','error','not_run')), output TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  FOREIGN KEY (institution_id, problem_id) REFERENCES coding_problems (institution_id, id) ON DELETE CASCADE,
  FOREIGN KEY (institution_id, student_member_id) REFERENCES institution_members (institution_id, id) ON DELETE CASCADE);

CREATE TABLE IF NOT EXISTS attendance (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  student_member_id BIGINT NOT NULL, subject_id BIGINT NOT NULL, class_date DATE NOT NULL, present BOOLEAN NOT NULL,
  UNIQUE (student_member_id, subject_id, class_date),
  FOREIGN KEY (institution_id, student_member_id) REFERENCES institution_members (institution_id, id) ON DELETE CASCADE,
  FOREIGN KEY (institution_id, subject_id) REFERENCES subjects (institution_id, id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS student_performance (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  student_member_id BIGINT NOT NULL UNIQUE, average_marks NUMERIC, attendance_pct NUMERIC,
  assignments_submitted INT NOT NULL DEFAULT 0, updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  FOREIGN KEY (institution_id, student_member_id) REFERENCES institution_members (institution_id, id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS login_activity (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  member_id BIGINT NOT NULL, day DATE NOT NULL, UNIQUE (member_id, day),
  FOREIGN KEY (institution_id, member_id) REFERENCES institution_members (institution_id, id) ON DELETE CASCADE);

CREATE TABLE IF NOT EXISTS chatbot_conversations (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  member_id BIGINT NOT NULL, title TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now(), UNIQUE (institution_id, id),
  FOREIGN KEY (institution_id, member_id) REFERENCES institution_members (institution_id, id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS chatbot_messages (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  conversation_id BIGINT NOT NULL, role TEXT NOT NULL CHECK (role IN ('user','assistant')), content TEXT NOT NULL,
  intent TEXT, sources JSONB NOT NULL DEFAULT '[]', created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  FOREIGN KEY (institution_id, conversation_id) REFERENCES chatbot_conversations (institution_id, id) ON DELETE CASCADE);

CREATE TABLE IF NOT EXISTS institution_modules (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  module_key TEXT NOT NULL, enabled BOOLEAN NOT NULL DEFAULT false, UNIQUE (institution_id, module_key));
CREATE TABLE IF NOT EXISTS module_items (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  module_key TEXT NOT NULL, title TEXT NOT NULL, description TEXT, details TEXT, file_id BIGINT,
  UNIQUE (institution_id, id), FOREIGN KEY (institution_id, file_id) REFERENCES files (institution_id, id));
CREATE TABLE IF NOT EXISTS activity_logs (
  id BIGSERIAL PRIMARY KEY, institution_id BIGINT NOT NULL REFERENCES institutions ON DELETE CASCADE,
  member_id BIGINT, action TEXT NOT NULL, entity TEXT NOT NULL, entity_id BIGINT, summary TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now());

CREATE TABLE IF NOT EXISTS sessions (
  id TEXT PRIMARY KEY, user_id BIGINT NOT NULL REFERENCES users ON DELETE CASCADE, user_agent TEXT, ip TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(), expires_at TIMESTAMPTZ NOT NULL, revoked_at TIMESTAMPTZ);
CREATE TABLE IF NOT EXISTS password_otps (
  id BIGSERIAL PRIMARY KEY, user_id BIGINT NOT NULL REFERENCES users ON DELETE CASCADE, code_hash TEXT NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL, attempts INT NOT NULL DEFAULT 0, reset_token_hash TEXT, used BOOLEAN NOT NULL DEFAULT false);

CREATE INDEX IF NOT EXISTS ix_members_scope ON institution_members (institution_id, role, branch_id, semester);
CREATE INDEX IF NOT EXISTS ix_rooms_cat ON rooms (institution_id, category);
CREATE INDEX IF NOT EXISTS ix_tt_scope ON timetables (institution_id, branch_id, semester);
CREATE INDEX IF NOT EXISTS ix_tte ON timetable_entries (timetable_id, day, start_time);
CREATE INDEX IF NOT EXISTS ix_assign_scope ON assignments (institution_id, branch_id, semester, due_at);
CREATE INDEX IF NOT EXISTS ix_ann ON announcements (institution_id, publish_at DESC);
CREATE INDEX IF NOT EXISTS ix_notif ON notifications (member_id, read_at, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_results_student ON results (student_member_id);
CREATE INDEX IF NOT EXISTS ix_logs ON activity_logs (institution_id, created_at DESC);
