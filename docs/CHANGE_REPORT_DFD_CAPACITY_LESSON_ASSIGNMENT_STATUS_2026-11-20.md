# Change report – DFD capacity, Lesson-linked assignments, status badges

## 1. Sĩ số lớp theo DFD 2.0 / 2.2

The DFD v2 document states that each class must have 5–10 learners, with `min_capacity` and `max_capacity` stored on CLASS (default 5 and 10). The implementation now enforces the same range at the database and application layers:

- `Class.min_capacity >= 5` and `Class.max_capacity <= 10` database constraints.
- `ClassForm` rejects values outside the DFD range.
- The manager cannot force-open a class below its minimum anymore; the bypass checkbox and service argument were removed.
- CSKH placement continues to count both WAITLISTED reservations with a class and ACTIVE enrollments, and rejects placement when the class reaches `max_capacity`.
- A migration normalizes legacy class capacity values into the permitted range before adding constraints.

## 2. Bài tập phải gắn với Lesson cụ thể

The DFD identifies D4 as storing assignment requirements and the recipients; the portal navigation is Course → Class → Lesson → related Assignment. The code now requires a Lesson when creating/saving/publishing a new assignment, and validates that the Lesson belongs to the same Course as the selected Class. The teacher form marks Lesson as required and no longer offers “Không gắn với bài học cụ thể”.

The student assignment list excludes legacy assignments without a Lesson, while teacher assignment detail displays a repair form. A teacher assigned to that class can attach the correct active Lesson from the same Course without recreating the assignment or losing recipients/submissions. The system deliberately does not guess a Lesson for historical tasks.

## 3. Màu trạng thái

`SkeletonListView` now detects columns configured with `get_*_status_display` and renders them through the shared `status_badge` helper. This applies to the standard management tables (Admin, CSKH, Teacher, TA) without hardcoding HTML in each list view. The existing `status-badge` CSS palette in `static/css/app.css` provides distinct green, amber, red, blue and gray states. Ticket detail also uses the shared badge.

## 4. Validation notes

- Python compile checks pass.
- Migration was authored to match the `Class` model constraints.
- Django `check`, migration checks and test suites still need to be run in the project's `.venv`; this packaging environment does not have Django installed.
- Existing Assignment rows with `lesson_id=NULL` are retained as historical data and are not assigned an arbitrary Lesson. A teacher must attach the correct Lesson in the assignment detail page before the student sees that task in the portal.
