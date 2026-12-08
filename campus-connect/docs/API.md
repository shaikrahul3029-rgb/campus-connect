# Campus Connect API

Send `Authorization: Bearer <token>` (from `POST /api/auth/login`) to protected endpoints. Errors are `{"error": "..."}`.
Lists accept `page` and `page_size`. Request body schemas are in `/api/openapi.json`.

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/api/announcements` | signed in | announcements |
| POST | `/api/auth/forgot-password` | public | forgot |
| POST | `/api/auth/login` | public | login |
| POST | `/api/auth/logout` | signed in | logout |
| POST | `/api/auth/register` | public | register |
| POST | `/api/auth/reset-password` | public | reset password |
| POST | `/api/auth/verify-otp` | public | verify otp |
| GET | `/api/campus/map` | signed in | campus map |
| GET | `/api/campus/rooms` | signed in | rooms |
| GET | `/api/chatbot/history` | signed in | history |
| POST | `/api/chatbot/message` | signed in | chat |
| GET | `/api/coding/problems` | student | problems |
| POST | `/api/coding/problems/{id}/submit` | student | attempt |
| GET | `/api/events` | signed in | events |
| GET | `/api/faculty/announcements` | signed in | List Announcements (paginated: page, page_size, q) |
| POST | `/api/faculty/announcements` | signed in | Create in Announcements (permission: announcements) |
| GET | `/api/faculty/assignments` | signed in | List Assignments (paginated: page, page_size, q) |
| POST | `/api/faculty/assignments` | signed in | Create in Assignments (permission: assignments) |
| GET | `/api/faculty/assignments/{id}/submissions` | faculty, admin | submissions |
| POST | `/api/faculty/attendance` | faculty, admin | save attendance |
| GET | `/api/faculty/attendance-sheet` | faculty, admin | attendance sheet |
| GET | `/api/faculty/branches` | signed in | List Branches (paginated: page, page_size, q) |
| POST | `/api/faculty/branches` | signed in | Create in Branches (permission: academics) |
| GET | `/api/faculty/campus-maps` | signed in | List Campus Maps (paginated: page, page_size, q) |
| POST | `/api/faculty/campus-maps` | signed in | Create in Campus Maps (permission: map) |
| GET | `/api/faculty/coding-problems` | signed in | List Coding Problems (paginated: page, page_size, q) |
| POST | `/api/faculty/coding-problems` | signed in | Create in Coding Problems (permission: coding) |
| GET | `/api/faculty/departments` | signed in | List Departments (paginated: page, page_size, q) |
| POST | `/api/faculty/departments` | signed in | Create in Departments (permission: academics) |
| GET | `/api/faculty/events` | signed in | List Events (paginated: page, page_size, q) |
| POST | `/api/faculty/events` | signed in | Create in Events (permission: events) |
| GET | `/api/faculty/exam-subjects` | signed in | List Exam Schedule (paginated: page, page_size, q) |
| POST | `/api/faculty/exam-subjects` | signed in | Create in Exam Schedule (permission: exams) |
| GET | `/api/faculty/examinations` | signed in | List Examinations (paginated: page, page_size, q) |
| POST | `/api/faculty/examinations` | signed in | Create in Examinations (permission: exams) |
| GET | `/api/faculty/logs` | admin | logs |
| GET | `/api/faculty/lookup/{resource}` | faculty, admin | Id and label pairs for dropdowns. |
| GET | `/api/faculty/members` | faculty, admin | members |
| PUT | `/api/faculty/members/{id}` | faculty, admin | edit member |
| GET | `/api/faculty/meta` | faculty, admin | meta |
| GET | `/api/faculty/module-items` | signed in | List Optional Module Content (paginated: page, page_size, q) |
| POST | `/api/faculty/module-items` | signed in | Create in Optional Module Content (permission: modules_content) |
| POST | `/api/faculty/notifications` | faculty, admin | broadcast |
| GET | `/api/faculty/overview` | faculty, admin | overview |
| GET | `/api/faculty/results` | signed in | List Marks and Results (paginated: page, page_size, q) |
| POST | `/api/faculty/results` | signed in | Create in Marks and Results (permission: results) |
| GET | `/api/faculty/rooms` | signed in | List Rooms (paginated: page, page_size, q) |
| POST | `/api/faculty/rooms` | signed in | Create in Rooms (permission: rooms) |
| GET | `/api/faculty/sections` | signed in | List Sections (paginated: page, page_size, q) |
| POST | `/api/faculty/sections` | signed in | Create in Sections (permission: academics) |
| GET | `/api/faculty/study-materials` | signed in | List Study Materials (paginated: page, page_size, q) |
| POST | `/api/faculty/study-materials` | signed in | Create in Study Materials (permission: syllabus) |
| GET | `/api/faculty/subjects` | signed in | List Subjects (paginated: page, page_size, q) |
| POST | `/api/faculty/subjects` | signed in | Create in Subjects (permission: academics) |
| PUT | `/api/faculty/submissions/{id}` | faculty, admin | grade |
| GET | `/api/faculty/syllabus` | signed in | List Syllabus (paginated: page, page_size, q) |
| POST | `/api/faculty/syllabus` | signed in | Create in Syllabus (permission: syllabus) |
| GET | `/api/faculty/timetable-entries` | signed in | List Timetable Slots (paginated: page, page_size, q) |
| POST | `/api/faculty/timetable-entries` | signed in | Create in Timetable Slots (permission: timetable) |
| GET | `/api/faculty/timetables` | signed in | List Timetables (paginated: page, page_size, q) |
| POST | `/api/faculty/timetables` | signed in | Create in Timetables (permission: timetable) |
| GET | `/api/faculty/{resource}` | faculty, admin | listing |
| POST | `/api/faculty/{resource}` | faculty, admin | create |
| PUT | `/api/faculty/{resource}/{id}` | faculty, admin | edit |
| DELETE | `/api/faculty/{resource}/{id}` | faculty, admin | delete |
| POST | `/api/files` | signed in | upload |
| GET | `/api/files/{id}` | signed in | download |
| POST | `/api/institutions` | public | create |
| PUT | `/api/institutions/{id}` | admin | edit |
| GET | `/api/institutions/{slug}` | public | portal |
| GET | `/api/library/syllabus` | signed in | Syllabus and study materials, filterable by department, branch, year, semester and subject. |
| GET | `/api/modules` | signed in | modules |
| PUT | `/api/modules/{key}` | admin | toggle |
| GET | `/api/modules/{key}/items` | signed in | module items |
| GET | `/api/notifications` | signed in | notifications |
| POST | `/api/notifications/read-all` | signed in | read all |
| POST | `/api/notifications/{id}/read` | signed in | read one |
| GET | `/api/public/join` | public | join info |
| GET | `/api/public/logo/{slug}` | public | logo |
| GET | `/api/settings` | signed in | get settings |
| PUT | `/api/settings` | signed in | put settings |
| POST | `/api/settings/password` | signed in | change password |
| GET | `/api/settings/sessions` | signed in | sessions |
| DELETE | `/api/settings/sessions/{sid}` | signed in | revoke |
| GET | `/api/student/assignments` | student | assignments |
| POST | `/api/student/assignments/{id}/submit` | student | submit |
| GET | `/api/student/dashboard` | student | dashboard |
| GET | `/api/student/examinations` | student | examinations |
| GET | `/api/student/performance` | student | performance route |
| GET | `/api/student/timetable` | signed in | timetable |

`/api/faculty/{resource}` covers: departments, branches, sections, subjects, rooms, campus-maps, timetables (alias `timetable`), timetable-entries, examinations, exam-subjects, results, syllabus, study-materials, assignments, announcements, events, coding-problems, module-items. Edit and delete with `PUT`/`DELETE /api/faculty/{resource}/{id}`.
