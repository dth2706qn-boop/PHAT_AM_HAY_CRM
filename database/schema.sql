-- DDL SQLite thực tế sau khi chạy `python manage.py migrate`
-- Tự sinh bằng `python manage.py export_schema`

CREATE TABLE "assignment" ("assignment_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "title" varchar(200) NOT NULL, "description" text NULL, "attachment_url" varchar(1000) NULL, "assigned_at" datetime NOT NULL, "due_at" datetime NULL, "assignment_status" varchar(20) NOT NULL, "allow_resubmission" bool NOT NULL, "max_attempts" integer unsigned NULL CHECK ("max_attempts" >= 0), "created_at" datetime NOT NULL, "updated_at" datetime NOT NULL, "class_id" bigint NOT NULL REFERENCES "class" ("class_id") DEFERRABLE INITIALLY DEFERRED, "created_by" bigint NOT NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, "instructions" text NULL, "expected_output" text NULL, "grading_criteria" text NULL, "lesson_id" bigint NULL REFERENCES "lesson" ("lesson_id") DEFERRABLE INITIALLY DEFERRED, "session_id" bigint NULL REFERENCES "session" ("session_id") DEFERRABLE INITIALLY DEFERRED, CONSTRAINT "ck_assignment_assignment_status_valid" CHECK ("assignment_status" IN ('DRAFT', 'PUBLISHED', 'CLOSED', 'CANCELLED')), CONSTRAINT "ck_assignment_max_attempts_positive" CHECK (("max_attempts" IS NULL OR "max_attempts" >= 1)), CONSTRAINT "ck_assignment_due_after_assigned" CHECK (("due_at" IS NULL OR "due_at" >= ("assigned_at"))));

CREATE TABLE "assignment_recipient" ("recipient_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "assigned_at" datetime NOT NULL, "recipient_status" varchar(20) NOT NULL, "assignment_id" bigint NOT NULL REFERENCES "assignment" ("assignment_id") DEFERRABLE INITIALLY DEFERRED, "enrollment_id" bigint NOT NULL REFERENCES "enrollment" ("enrollment_id") DEFERRABLE INITIALLY DEFERRED, CONSTRAINT "ck_assignment_recipient_recipient_status_valid" CHECK ("recipient_status" IN ('ASSIGNED', 'CANCELLED')), CONSTRAINT "uq_recipient_assignment_enrollment" UNIQUE ("assignment_id", "enrollment_id"));

CREATE TABLE "attendance" ("attendance_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "attendance_status" varchar(20) NOT NULL, "recorded_at" datetime NOT NULL, "notes" text NULL, "recorded_by" bigint NOT NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, "enrollment_id" bigint NOT NULL REFERENCES "enrollment" ("enrollment_id") DEFERRABLE INITIALLY DEFERRED, "session_id" bigint NOT NULL REFERENCES "session" ("session_id") DEFERRABLE INITIALLY DEFERRED, CONSTRAINT "ck_attendance_attendance_status_valid" CHECK ("attendance_status" IN ('PRESENT', 'ABSENT', 'LATE', 'EXCUSED')), CONSTRAINT "uq_attendance_session_enrollment" UNIQUE ("session_id", "enrollment_id"));

CREATE TABLE "auth_group" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "name" varchar(150) NOT NULL UNIQUE);

CREATE TABLE "auth_group_permissions" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "group_id" integer NOT NULL REFERENCES "auth_group" ("id") DEFERRABLE INITIALLY DEFERRED, "permission_id" integer NOT NULL REFERENCES "auth_permission" ("id") DEFERRABLE INITIALLY DEFERRED);

CREATE TABLE "auth_permission" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "content_type_id" integer NOT NULL REFERENCES "django_content_type" ("id") DEFERRABLE INITIALLY DEFERRED, "codename" varchar(100) NOT NULL, "name" varchar(255) NOT NULL);

CREATE TABLE "auth_user" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "password" varchar(128) NOT NULL, "last_login" datetime NULL, "is_superuser" bool NOT NULL, "username" varchar(150) NOT NULL UNIQUE, "last_name" varchar(150) NOT NULL, "email" varchar(254) NOT NULL, "is_staff" bool NOT NULL, "is_active" bool NOT NULL, "date_joined" datetime NOT NULL, "first_name" varchar(150) NOT NULL);

CREATE TABLE "auth_user_groups" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "user_id" integer NOT NULL REFERENCES "auth_user" ("id") DEFERRABLE INITIALLY DEFERRED, "group_id" integer NOT NULL REFERENCES "auth_group" ("id") DEFERRABLE INITIALLY DEFERRED);

CREATE TABLE "auth_user_user_permissions" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "user_id" integer NOT NULL REFERENCES "auth_user" ("id") DEFERRABLE INITIALLY DEFERRED, "permission_id" integer NOT NULL REFERENCES "auth_permission" ("id") DEFERRABLE INITIALLY DEFERRED);

CREATE TABLE "care_activity" ("care_activity_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "activity_type" varchar(50) NOT NULL, "content" text NOT NULL, "result" text NULL, "next_action_at" datetime NULL, "activity_at" datetime NOT NULL, "performed_by" bigint NOT NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, "student_id" bigint NOT NULL REFERENCES "student" ("student_id") DEFERRABLE INITIALLY DEFERRED, "care_ticket_id" bigint NULL REFERENCES "care_ticket" ("care_ticket_id") DEFERRABLE INITIALLY DEFERRED, "conversation_id" bigint NULL REFERENCES "conversation" ("conversation_id") DEFERRABLE INITIALLY DEFERRED, CONSTRAINT "ck_care_activity_activity_type_valid" CHECK ("activity_type" IN ('PERIODIC_CARE', 'SERVICE_SUPPORT', 'SCHEDULE_REMINDER', 'RE_ENROLLMENT_CARE', 'LEARNING_SUPPORT', 'PRONUNCIATION_SUPPORT', 'TECHNICAL_SUPPORT')));

CREATE TABLE "care_ticket" ("care_ticket_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "ticket_category" varchar(50) NOT NULL, "title" varchar(200) NOT NULL, "description" text NOT NULL, "priority" varchar(20) NOT NULL, "ticket_status" varchar(30) NOT NULL, "created_at" datetime NOT NULL, "updated_at" datetime NOT NULL, "resolved_at" datetime NULL, "assigned_to" bigint NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, "student_id" bigint NOT NULL REFERENCES "student" ("student_id") DEFERRABLE INITIALLY DEFERRED, "conversation_id" bigint NULL REFERENCES "conversation" ("conversation_id") DEFERRABLE INITIALLY DEFERRED, "due_at" datetime NULL, CONSTRAINT "ck_care_ticket_ticket_category_valid" CHECK ("ticket_category" IN ('REGISTRATION', 'TUITION', 'SCHEDULE', 'CLASS_TRANSFER', 'MAKEUP_CLASS', 'SERVICE_FEEDBACK', 'LESSON_QUESTION', 'ASSIGNMENT_HELP', 'PRONUNCIATION_PRACTICE', 'TECHNICAL')), CONSTRAINT "ck_care_ticket_priority_valid" CHECK ("priority" IN ('LOW', 'MEDIUM', 'HIGH')), CONSTRAINT "ck_care_ticket_ticket_status_valid" CHECK ("ticket_status" IN ('NEW', 'IN_PROGRESS', 'WAITING_RESPONSE', 'RESOLVED', 'CLOSED')), CONSTRAINT "ck_care_ticket_resolved_at_consistent" CHECK ((("resolved_at" IS NOT NULL AND "ticket_status" IN ('RESOLVED', 'CLOSED')) OR ("resolved_at" IS NULL AND "ticket_status" IN ('NEW', 'IN_PROGRESS', 'WAITING_RESPONSE')))));

CREATE TABLE "class" ("class_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "class_name" varchar(150) NOT NULL, "start_date" date NULL, "end_date" date NULL, "min_capacity" integer unsigned NOT NULL CHECK ("min_capacity" >= 0), "max_capacity" integer unsigned NOT NULL CHECK ("max_capacity" >= 0), "class_status" varchar(20) NOT NULL, "created_at" datetime NOT NULL, "updated_at" datetime NOT NULL, "course_id" bigint NOT NULL REFERENCES "course" ("course_id") DEFERRABLE INITIALLY DEFERRED, CONSTRAINT "ck_class_class_status_valid" CHECK ("class_status" IN ('PLANNED', 'WAITING', 'OPEN', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED')), CONSTRAINT "ck_class_min_le_max" CHECK ("min_capacity" <= ("max_capacity")), CONSTRAINT "ck_class_end_after_start" CHECK (("start_date" IS NULL OR "end_date" IS NULL OR "end_date" >= ("start_date"))), CONSTRAINT "ck_class_min_capacity_at_least_5" CHECK ("min_capacity" >= 5), CONSTRAINT "ck_class_max_capacity_at_most_10" CHECK ("max_capacity" <= 10));

CREATE TABLE "class_staff" ("class_staff_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "assignment_role" varchar(30) NOT NULL, "assigned_at" datetime NOT NULL, "assignment_status" varchar(20) NOT NULL, "assigned_by" bigint NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, "class_id" bigint NOT NULL REFERENCES "class" ("class_id") DEFERRABLE INITIALLY DEFERRED, "staff_id" bigint NOT NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, CONSTRAINT "ck_class_staff_assignment_role_valid" CHECK ("assignment_role" IN ('TEACHER', 'TEACHING_ASSISTANT')), CONSTRAINT "ck_class_staff_assignment_status_valid" CHECK ("assignment_status" IN ('ACTIVE', 'INACTIVE')));

CREATE TABLE "consultation_log" ("consultation_log_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "interaction_type" varchar(50) NOT NULL, "channel" varchar(30) NOT NULL, "content" text NOT NULL, "result" text NULL, "next_follow_up_at" datetime NULL, "interaction_at" datetime NOT NULL, "performed_by" bigint NOT NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, "lead_id" bigint NOT NULL REFERENCES "lead" ("lead_id") DEFERRABLE INITIALLY DEFERRED, "updated_at" datetime NULL, "updated_by" bigint NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, CONSTRAINT "ck_consultation_log_interaction_type_valid" CHECK ("interaction_type" IN ('CONSULTATION', 'FOLLOW_UP', 'PLACEMENT_TEST', 'REGISTRATION_CONFIRMED', 'OTHER')), CONSTRAINT "ck_consultation_log_channel_valid" CHECK ("channel" IN ('PHONE', 'ZALO', 'FACEBOOK', 'EMAIL', 'IN_PERSON', 'OTHER')));

CREATE TABLE "consultation_log_revision" ("revision_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "edited_at" datetime NOT NULL, "old_content" text NOT NULL, "old_result" text NULL, "old_next_follow_up_at" datetime NULL, "new_content" text NOT NULL, "new_result" text NULL, "new_next_follow_up_at" datetime NULL, "edit_reason" varchar(255) NULL, "consultation_log_id" bigint NOT NULL REFERENCES "consultation_log" ("consultation_log_id") DEFERRABLE INITIALLY DEFERRED, "edited_by" bigint NOT NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED);

CREATE TABLE "conversation" ("conversation_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "conversation_type" varchar(30) NOT NULL, "subject" varchar(200) NULL, "channel" varchar(30) NOT NULL, "conversation_status" varchar(20) NOT NULL, "started_at" datetime NOT NULL, "closed_at" datetime NULL, "created_by" bigint NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, "student_id" bigint NOT NULL REFERENCES "student" ("student_id") DEFERRABLE INITIALLY DEFERRED, "assigned_to" bigint NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, "read_cursors" text NOT NULL CHECK ((JSON_VALID("read_cursors") OR "read_cursors" IS NULL)), CONSTRAINT "ck_conversation_conversation_type_valid" CHECK ("conversation_type" IN ('SERVICE_SUPPORT', 'LEARNING_SUPPORT')), CONSTRAINT "ck_conversation_channel_valid" CHECK ("channel" IN ('CRM_CHAT', 'FACEBOOK', 'ZALO', 'PHONE')), CONSTRAINT "ck_conversation_conversation_status_valid" CHECK ("conversation_status" IN ('PENDING', 'IN_PROGRESS', 'CLOSED')), CONSTRAINT "ck_conversation_closed_at_consistent" CHECK ((("closed_at" IS NOT NULL AND "conversation_status" = 'CLOSED') OR ("closed_at" IS NULL AND "conversation_status" IN ('PENDING', 'IN_PROGRESS')))));

CREATE TABLE "course" ("course_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "course_name" varchar(150) NOT NULL, "description" text NULL, "level" varchar(50) NULL, "duration" integer unsigned NOT NULL CHECK ("duration" >= 0), "tuition_fee" decimal NOT NULL, "course_status" varchar(20) NOT NULL, "created_at" datetime NOT NULL, "updated_at" datetime NOT NULL, "category" varchar(12) NULL, CONSTRAINT "ck_course_course_status_valid" CHECK ("course_status" IN ('ACTIVE', 'INACTIVE')), CONSTRAINT "ck_course_tuition_non_negative" CHECK ("tuition_fee" >= '0'), CONSTRAINT "ck_course_duration_positive" CHECK ("duration" >= 1), CONSTRAINT "ck_course_category_valid_or_legacy_null" CHECK (("category" IS NULL OR "category" IN ('ADULT', 'CHILDREN'))));

CREATE TABLE "django_admin_log" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "object_id" text NULL, "object_repr" varchar(200) NOT NULL, "action_flag" smallint unsigned NOT NULL CHECK ("action_flag" >= 0), "change_message" text NOT NULL, "content_type_id" integer NULL REFERENCES "django_content_type" ("id") DEFERRABLE INITIALLY DEFERRED, "user_id" integer NOT NULL REFERENCES "auth_user" ("id") DEFERRABLE INITIALLY DEFERRED, "action_time" datetime NOT NULL);

CREATE TABLE "django_content_type" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "app_label" varchar(100) NOT NULL, "model" varchar(100) NOT NULL);

CREATE TABLE "django_migrations" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "app" varchar(255) NOT NULL, "name" varchar(255) NOT NULL, "applied" datetime NOT NULL);

CREATE TABLE "django_session" ("session_key" varchar(40) NOT NULL PRIMARY KEY, "session_data" text NOT NULL, "expire_date" datetime NOT NULL);

CREATE TABLE "enrollment" ("enrollment_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "registration_date" date NOT NULL, "tuition_fee" decimal NOT NULL, "payment_status" varchar(20) NOT NULL, "enrollment_status" varchar(20) NOT NULL, "confirmed_at" datetime NULL, "created_at" datetime NOT NULL, "updated_at" datetime NOT NULL, "class_id" bigint NULL REFERENCES "class" ("class_id") DEFERRABLE INITIALLY DEFERRED, "confirmed_by" bigint NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, "course_id" bigint NOT NULL REFERENCES "course" ("course_id") DEFERRABLE INITIALLY DEFERRED, "student_id" bigint NOT NULL REFERENCES "student" ("student_id") DEFERRABLE INITIALLY DEFERRED, CONSTRAINT "ck_enrollment_enrollment_status_valid" CHECK ("enrollment_status" IN ('PENDING', 'WAITLISTED', 'ACTIVE', 'COMPLETED', 'CANCELLED')), CONSTRAINT "ck_enrollment_payment_status_valid" CHECK ("payment_status" IN ('UNPAID', 'PAID')), CONSTRAINT "ck_enrollment_tuition_non_negative" CHECK ("tuition_fee" >= '0'), CONSTRAINT "ck_enrollment_active_requires_class" CHECK (NOT ("class_id" IS NULL AND "enrollment_status" = 'ACTIVE')), CONSTRAINT "ck_enrollment_confirmed_has_confirmer" CHECK ((NOT ("enrollment_status" IN ('WAITLISTED', 'ACTIVE', 'COMPLETED')) OR ("confirmed_at" IS NOT NULL AND "confirmed_by" IS NOT NULL))));

CREATE TABLE "facebook_inbound_message" ("facebook_message_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "external_message_id" varchar(255) NOT NULL UNIQUE, "sender_id" varchar(255) NOT NULL, "sender_name" varchar(150) NULL, "content" text NULL, "attachment_url" varchar(1000) NULL, "received_at" datetime NOT NULL, "verification_status" varchar(30) NOT NULL, "conversation_id" bigint NULL REFERENCES "conversation" ("conversation_id") DEFERRABLE INITIALLY DEFERRED, "linked_student_id" bigint NULL REFERENCES "student" ("student_id") DEFERRABLE INITIALLY DEFERRED, "linked_lead_id" bigint NULL REFERENCES "lead" ("lead_id") DEFERRABLE INITIALLY DEFERRED, "acknowledged_at" datetime NULL, "acknowledged_by" bigint NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, "attachment_type" varchar(30) NULL, "inquiry_type" varchar(30) NULL, "is_demo" bool NOT NULL, CONSTRAINT "ck_facebook_inbound_message_verification_status_valid" CHECK ("verification_status" IN ('UNVERIFIED', 'LEAD', 'STUDENT', 'IGNORED')), CONSTRAINT "ck_fb_msg_not_both_lead_student" CHECK (("linked_lead_id" IS NULL OR "linked_student_id" IS NULL)), CONSTRAINT "ck_fb_msg_conversation_requires_student" CHECK (("conversation_id" IS NULL OR "linked_student_id" IS NOT NULL)), CONSTRAINT "ck_fb_msg_status_matches_link" CHECK ((("linked_lead_id" IS NOT NULL AND "verification_status" = 'LEAD') OR ("linked_student_id" IS NOT NULL AND "verification_status" = 'STUDENT') OR ("linked_lead_id" IS NULL AND "linked_student_id" IS NULL AND "verification_status" IN ('UNVERIFIED', 'IGNORED')))), CONSTRAINT "ck_fb_msg_inquiry_type_valid" CHECK (("inquiry_type" IS NULL OR "inquiry_type" IN ('REGISTRATION_CONFIRM', 'INFO_CONFIRM', 'COURSE_CONSULT', 'TUITION', 'SCHEDULE', 'CURRICULUM', 'OTHER'))));

CREATE TABLE "facebook_outbound_message" ("outbound_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "recipient_psid" varchar(255) NOT NULL, "content" text NOT NULL, "source" varchar(20) NOT NULL, "messaging_type" varchar(20) NOT NULL, "message_tag" varchar(40) NULL, "send_status" varchar(20) NOT NULL, "delivery_status" varchar(20) NOT NULL, "external_message_id" varchar(255) NULL UNIQUE, "error_code" varchar(30) NULL, "error_message" text NULL, "created_at" datetime NOT NULL, "sent_at" datetime NULL, "delivered_at" datetime NULL, "read_at" datetime NULL, "is_demo" bool NOT NULL, "linked_lead_id" bigint NULL REFERENCES "lead" ("lead_id") DEFERRABLE INITIALLY DEFERRED, "linked_student_id" bigint NULL REFERENCES "student" ("student_id") DEFERRABLE INITIALLY DEFERRED, "reply_to_id" bigint NULL REFERENCES "facebook_inbound_message" ("facebook_message_id") DEFERRABLE INITIALLY DEFERRED, "sent_by" bigint NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, CONSTRAINT "ck_facebook_outbound_message_source_valid" CHECK ("source" IN ('CRM', 'PAGE_ECHO')), CONSTRAINT "ck_facebook_outbound_message_send_status_valid" CHECK ("send_status" IN ('PENDING', 'SENT', 'FAILED', 'BLOCKED')), CONSTRAINT "ck_facebook_outbound_message_delivery_status_valid" CHECK ("delivery_status" IN ('UNKNOWN', 'DELIVERED', 'READ')), CONSTRAINT "ck_fb_out_sent_has_mid" CHECK ((NOT ("send_status" = 'SENT') OR "external_message_id" IS NOT NULL OR "is_demo")), CONSTRAINT "ck_fb_out_not_both_lead_student" CHECK (("linked_lead_id" IS NULL OR "linked_student_id" IS NULL)));

CREATE TABLE "facebook_webhook_event" ("webhook_event_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "event_key" varchar(128) NOT NULL UNIQUE, "event_type" varchar(30) NOT NULL, "sender_psid" varchar(255) NULL, "payload" text NOT NULL CHECK ((JSON_VALID("payload") OR "payload" IS NULL)), "process_status" varchar(20) NOT NULL, "error_message" text NULL, "delivery_count" integer unsigned NOT NULL CHECK ("delivery_count" >= 0), "received_at" datetime NOT NULL, "last_received_at" datetime NOT NULL, CONSTRAINT "ck_facebook_webhook_event_process_status_valid" CHECK ("process_status" IN ('PROCESSED', 'IGNORED', 'FAILED')));

CREATE TABLE "feedback" ("feedback_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "feedback_type" varchar(30) NOT NULL, "content" text NOT NULL, "learning_progress" text NULL, "feedback_status" varchar(20) NOT NULL, "reviewed_at" datetime NULL, "created_at" datetime NOT NULL, "updated_at" datetime NOT NULL, "created_by" bigint NOT NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, "enrollment_id" bigint NOT NULL REFERENCES "enrollment" ("enrollment_id") DEFERRABLE INITIALLY DEFERRED, "reviewed_by" bigint NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, "submission_id" bigint NULL REFERENCES "submission" ("submission_id") DEFERRABLE INITIALLY DEFERRED, "student_read_at" datetime NULL, "score" decimal NULL, CONSTRAINT "ck_feedback_feedback_type_valid" CHECK ("feedback_type" IN ('SUBMISSION', 'PROGRESS')), CONSTRAINT "ck_feedback_feedback_status_valid" CHECK ("feedback_status" IN ('DRAFT', 'PENDING_REVIEW', 'APPROVED', 'REJECTED')), CONSTRAINT "ck_feedback_reviewed_has_reviewer" CHECK ((NOT ("feedback_status" IN ('APPROVED', 'REJECTED')) OR ("reviewed_at" IS NOT NULL AND "reviewed_by" IS NOT NULL))), CONSTRAINT "ck_feedback_type_matches_submission" CHECK ((("feedback_type" = 'SUBMISSION' AND "submission_id" IS NOT NULL) OR ("feedback_type" = 'PROGRESS' AND "submission_id" IS NULL))), CONSTRAINT "ck_feedback_score_range" CHECK (("score" IS NULL OR ("score" >= '0' AND "score" <= '10'))));

CREATE TABLE "lead" ("lead_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "full_name" varchar(150) NOT NULL, "phone" varchar(20) NOT NULL, "email" varchar(254) NULL, "lead_source" varchar(50) NOT NULL, "learning_need" text NULL, "initial_assessment" text NULL, "lead_status" varchar(30) NOT NULL, "created_at" datetime NOT NULL, "updated_at" datetime NOT NULL, "assigned_to" bigint NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, CONSTRAINT "ck_lead_lead_status_valid" CHECK ("lead_status" IN ('NEW', 'CONSULTING', 'REGISTERED', 'CONVERTED', 'NOT_CONTINUING')), CONSTRAINT "ck_lead_lead_source_valid" CHECK ("lead_source" IN ('FACEBOOK', 'ZALO', 'WEBSITE', 'PHONE', 'WALK_IN', 'REFERRAL', 'OTHER')));

CREATE TABLE "lesson" ("lesson_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "lesson_number" integer unsigned NOT NULL CHECK ("lesson_number" >= 0), "title" varchar(200) NOT NULL, "objectives" text NULL, "content" text NULL, "preparation" text NULL, "material_url" varchar(1000) NULL, "estimated_minutes" integer unsigned NULL CHECK ("estimated_minutes" >= 0), "lesson_status" varchar(12) NOT NULL, "created_at" datetime NOT NULL, "updated_at" datetime NOT NULL, "course_id" bigint NOT NULL REFERENCES "course" ("course_id") DEFERRABLE INITIALLY DEFERRED, CONSTRAINT "uq_lesson_course_number" UNIQUE ("course_id", "lesson_number"), CONSTRAINT "ck_lesson_number_positive" CHECK ("lesson_number" >= 1), CONSTRAINT "ck_lesson_estimated_minutes_positive" CHECK (("estimated_minutes" IS NULL OR "estimated_minutes" >= 1)), CONSTRAINT "ck_lesson_lesson_status_valid" CHECK ("lesson_status" IN ('ACTIVE', 'INACTIVE')));

CREATE TABLE "message" ("message_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "message_type" varchar(30) NOT NULL, "content" text NULL, "attachment_url" varchar(1000) NULL, "sent_at" datetime NOT NULL, "message_status" varchar(20) NOT NULL, "conversation_id" bigint NOT NULL REFERENCES "conversation" ("conversation_id") DEFERRABLE INITIALLY DEFERRED, "sender_id" integer NOT NULL REFERENCES "auth_user" ("id") DEFERRABLE INITIALLY DEFERRED, CONSTRAINT "ck_message_message_type_valid" CHECK ("message_type" IN ('TEXT', 'ATTACHMENT')), CONSTRAINT "ck_message_message_status_valid" CHECK ("message_status" IN ('SENT', 'READ')), CONSTRAINT "ck_message_has_content_or_attachment" CHECK ((("content" IS NOT NULL AND NOT ("content" = '' AND "content" IS NOT NULL)) OR ("attachment_url" IS NOT NULL AND NOT ("attachment_url" = '' AND "attachment_url" IS NOT NULL)))));

CREATE TABLE "placement_assessment" ("assessment_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "request_note" text NOT NULL, "candidate_work" text NULL, "audio_file" varchar(255) NULL, "audio_url" varchar(1000) NULL, "attachment_file" varchar(255) NULL, "attachment_url" varchar(1000) NULL, "assessment_status" varchar(20) NOT NULL, "requested_at" datetime NOT NULL, "accepted_at" datetime NULL, "started_at" datetime NULL, "evaluated_at" datetime NULL, "result_sent_at" datetime NULL, "cancelled_at" datetime NULL, "cancel_reason" varchar(255) NULL, "pronunciation_score" decimal NULL, "english_score" decimal NULL, "pronunciation_result" text NULL, "english_result" text NULL, "recommended_level" varchar(50) NULL, "teacher_comment" text NULL, "updated_at" datetime NOT NULL, "assigned_teacher" bigint NOT NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, "evaluated_by" bigint NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, "lead_id" bigint NOT NULL REFERENCES "lead" ("lead_id") DEFERRABLE INITIALLY DEFERRED, "recommended_course_id" bigint NULL REFERENCES "course" ("course_id") DEFERRABLE INITIALLY DEFERRED, "requested_by" bigint NOT NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, CONSTRAINT "ck_placement_assessment_assessment_status_valid" CHECK ("assessment_status" IN ('PENDING', 'ACCEPTED', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED')), CONSTRAINT "ck_assess_pron_score_range" CHECK (("pronunciation_score" IS NULL OR ("pronunciation_score" >= '0' AND "pronunciation_score" <= '10'))), CONSTRAINT "ck_assess_english_score_range" CHECK (("english_score" IS NULL OR ("english_score" >= '0' AND "english_score" <= '10'))), CONSTRAINT "ck_assess_completed_has_result" CHECK ((NOT ("assessment_status" = 'COMPLETED') OR ("evaluated_at" IS NOT NULL AND "evaluated_by" IS NOT NULL AND "result_sent_at" IS NOT NULL))), CONSTRAINT "ck_assess_cancelled_has_time" CHECK ((NOT ("assessment_status" = 'CANCELLED') OR "cancelled_at" IS NOT NULL)));

CREATE TABLE "placement_assessment_history" ("history_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "action" varchar(20) NOT NULL, "old_status" varchar(20) NULL, "new_status" varchar(20) NOT NULL, "note" text NULL, "snapshot" text NULL CHECK ((JSON_VALID("snapshot") OR "snapshot" IS NULL)), "created_at" datetime NOT NULL, "assessment_id" bigint NOT NULL REFERENCES "placement_assessment" ("assessment_id") DEFERRABLE INITIALLY DEFERRED, "performed_by" bigint NOT NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, CONSTRAINT "ck_placement_assessment_history_action_valid" CHECK ("action" IN ('CREATED', 'ACCEPTED', 'STARTED', 'DRAFT_SAVED', 'RESULT_SENT', 'REOPENED', 'REASSIGNED', 'CANCELLED')));

CREATE TABLE "pronunciation_error" ("pronunciation_error_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "error_code" varchar(30) NOT NULL UNIQUE, "error_category" varchar(50) NULL, "error_name" varchar(200) NOT NULL, "description" text NULL, "example" text NULL, "suggested_correction" text NULL, "error_status" varchar(20) NOT NULL, "created_at" datetime NOT NULL, "updated_at" datetime NOT NULL, "created_by" bigint NOT NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, CONSTRAINT "ck_pronunciation_error_error_status_valid" CHECK ("error_status" IN ('ACTIVE', 'INACTIVE')), CONSTRAINT "ck_pronunciation_error_category_valid" CHECK (("error_category" IS NULL OR "error_category" IN ('VOWEL', 'CONSONANT', 'FINAL_SOUND', 'STRESS', 'INTONATION', 'CONNECTED_SPEECH', 'OTHER'))));

CREATE TABLE "pronunciation_history" ("pronunciation_history_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "old_status" varchar(20) NULL, "new_status" varchar(20) NOT NULL, "note" text NULL, "updated_at" datetime NOT NULL, "updated_by" bigint NOT NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, "student_pronunciation_error_id" bigint NOT NULL REFERENCES "student_pronunciation_error" ("student_pronunciation_error_id") DEFERRABLE INITIALLY DEFERRED, CONSTRAINT "ck_pronunciation_history_new_status_valid" CHECK ("new_status" IN ('NEW', 'IMPROVING', 'IMPROVED')), CONSTRAINT "ck_pron_history_valid_transition" CHECK ((("new_status" = 'NEW' AND "old_status" IS NULL) OR ("new_status" = 'IMPROVING' AND "old_status" = 'NEW') OR ("new_status" = 'IMPROVED' AND "old_status" = 'IMPROVING'))));

CREATE TABLE "session" ("session_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "session_number" integer unsigned NOT NULL CHECK ("session_number" >= 0), "session_date" date NOT NULL, "start_time" time NOT NULL, "end_time" time NOT NULL, "meeting_link" varchar(500) NULL, "session_status" varchar(20) NOT NULL, "notes" text NULL, "created_at" datetime NOT NULL, "class_id" bigint NOT NULL REFERENCES "class" ("class_id") DEFERRABLE INITIALLY DEFERRED, "lesson_content" text NULL, "lesson_id" bigint NULL REFERENCES "lesson" ("lesson_id") DEFERRABLE INITIALLY DEFERRED, CONSTRAINT "ck_session_session_status_valid" CHECK ("session_status" IN ('SCHEDULED', 'COMPLETED', 'CANCELLED')), CONSTRAINT "uq_session_class_number" UNIQUE ("class_id", "session_number"), CONSTRAINT "ck_session_number_positive" CHECK ("session_number" >= 1), CONSTRAINT "ck_session_end_after_start" CHECK ("end_time" > ("start_time")));

CREATE TABLE "staff" ("staff_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "staff_code" varchar(30) NOT NULL UNIQUE, "staff_name" varchar(150) NOT NULL, "staff_type" varchar(30) NOT NULL, "department" varchar(100) NULL, "hire_date" date NULL, "staff_status" varchar(20) NOT NULL, "created_at" datetime NOT NULL, "updated_at" datetime NOT NULL, "user_id" integer NOT NULL UNIQUE REFERENCES "auth_user" ("id") DEFERRABLE INITIALLY DEFERRED, CONSTRAINT "ck_staff_staff_type_valid" CHECK ("staff_type" IN ('MANAGER', 'CSKH', 'TEACHER', 'TEACHING_ASSISTANT')), CONSTRAINT "ck_staff_staff_status_valid" CHECK ("staff_status" IN ('ACTIVE', 'INACTIVE')));

CREATE TABLE "student" ("student_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "full_name" varchar(150) NOT NULL, "phone" varchar(20) NOT NULL, "email" varchar(254) NULL, "date_of_birth" date NULL, "contact_preference" varchar(30) NULL, "student_status" varchar(20) NOT NULL, "created_at" datetime NOT NULL, "updated_at" datetime NOT NULL, "converted_from_lead_id" bigint NULL UNIQUE REFERENCES "lead" ("lead_id") DEFERRABLE INITIALLY DEFERRED, "user_id" integer NULL UNIQUE REFERENCES "auth_user" ("id") DEFERRABLE INITIALLY DEFERRED, CONSTRAINT "ck_student_student_status_valid" CHECK ("student_status" IN ('ACTIVE', 'INACTIVE')), CONSTRAINT "ck_student_contact_preference_valid" CHECK (("contact_preference" IS NULL OR "contact_preference" IN ('PHONE', 'ZALO', 'FACEBOOK', 'EMAIL', 'CRM_CHAT'))));

CREATE TABLE "student_pronunciation_error" ("student_pronunciation_error_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "current_status" varchar(20) NOT NULL, "note" text NULL, "identified_at" datetime NOT NULL, "last_reviewed_at" datetime NULL, "created_at" datetime NOT NULL, "updated_at" datetime NOT NULL, "identified_by" bigint NOT NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, "pronunciation_error_id" bigint NOT NULL REFERENCES "pronunciation_error" ("pronunciation_error_id") DEFERRABLE INITIALLY DEFERRED, "source_submission_id" bigint NULL REFERENCES "submission" ("submission_id") DEFERRABLE INITIALLY DEFERRED, "pronunciation_profile_id" bigint NOT NULL REFERENCES "student_pronunciation_profile" ("pronunciation_profile_id") DEFERRABLE INITIALLY DEFERRED, CONSTRAINT "ck_student_pronunciation_error_current_status_valid" CHECK ("current_status" IN ('NEW', 'IMPROVING', 'IMPROVED')));

CREATE TABLE "student_pronunciation_profile" ("pronunciation_profile_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "summary" text NULL, "confirmed_at" datetime NULL, "last_reviewed_at" datetime NULL, "created_at" datetime NOT NULL, "updated_at" datetime NOT NULL, "confirmed_by" bigint NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, "student_id" bigint NOT NULL UNIQUE REFERENCES "student" ("student_id") DEFERRABLE INITIALLY DEFERRED, CONSTRAINT "ck_pron_profile_confirmation_consistent" CHECK ((("confirmed_at" IS NULL AND "confirmed_by" IS NULL) OR ("confirmed_at" IS NOT NULL AND "confirmed_by" IS NOT NULL))));

CREATE TABLE "submission" ("submission_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "file_url" varchar(1000) NULL, "submission_content" text NULL, "submitted_at" datetime NOT NULL, "submission_status" varchar(20) NOT NULL, "is_final" bool NOT NULL, "feedback_note" text NULL, "created_at" datetime NOT NULL, "recipient_id" bigint NOT NULL REFERENCES "assignment_recipient" ("recipient_id") DEFERRABLE INITIALLY DEFERRED, CONSTRAINT "ck_submission_submission_status_valid" CHECK ("submission_status" IN ('SUBMITTED', 'LATE', 'UNDER_REVIEW', 'REVIEWED', 'CANCELLED')), CONSTRAINT "ck_submission_has_content" CHECK ((("file_url" IS NOT NULL AND NOT ("file_url" = '' AND "file_url" IS NOT NULL)) OR ("submission_content" IS NOT NULL AND NOT ("submission_content" = '' AND "submission_content" IS NOT NULL)))));

CREATE TABLE "ticket_history" ("ticket_history_id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "old_status" varchar(30) NULL, "new_status" varchar(30) NOT NULL, "change_note" text NULL, "changed_at" datetime NOT NULL, "care_ticket_id" bigint NOT NULL REFERENCES "care_ticket" ("care_ticket_id") DEFERRABLE INITIALLY DEFERRED, "changed_by" bigint NOT NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, "new_assigned_to" bigint NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, "old_assigned_to" bigint NULL REFERENCES "staff" ("staff_id") DEFERRABLE INITIALLY DEFERRED, CONSTRAINT "ck_ticket_history_new_status_valid" CHECK ("new_status" IN ('NEW', 'IN_PROGRESS', 'WAITING_RESPONSE', 'RESOLVED', 'CLOSED')));

CREATE INDEX "assignment_class_id_cbe39160" ON "assignment" ("class_id");

CREATE INDEX "assignment_created_by_6a27555a" ON "assignment" ("created_by");

CREATE INDEX "assignment_lesson_id_3e74755a" ON "assignment" ("lesson_id");

CREATE INDEX "assignment_recipient_assignment_id_4a440f40" ON "assignment_recipient" ("assignment_id");

CREATE INDEX "assignment_recipient_enrollment_id_d2270cf0" ON "assignment_recipient" ("enrollment_id");

CREATE INDEX "assignment_session_id_8ddde3c7" ON "assignment" ("session_id");

CREATE INDEX "attendance_enrollment_id_be7ff56a" ON "attendance" ("enrollment_id");

CREATE INDEX "attendance_recorded_by_717ebd6b" ON "attendance" ("recorded_by");

CREATE INDEX "attendance_session_id_bdf747fa" ON "attendance" ("session_id");

CREATE INDEX "auth_group_permissions_group_id_b120cbf9" ON "auth_group_permissions" ("group_id");

CREATE UNIQUE INDEX "auth_group_permissions_group_id_permission_id_0cd325b0_uniq" ON "auth_group_permissions" ("group_id", "permission_id");

CREATE INDEX "auth_group_permissions_permission_id_84c5c92e" ON "auth_group_permissions" ("permission_id");

CREATE INDEX "auth_permission_content_type_id_2f476e4b" ON "auth_permission" ("content_type_id");

CREATE UNIQUE INDEX "auth_permission_content_type_id_codename_01ab375a_uniq" ON "auth_permission" ("content_type_id", "codename");

CREATE INDEX "auth_user_groups_group_id_97559544" ON "auth_user_groups" ("group_id");

CREATE INDEX "auth_user_groups_user_id_6a12ed8b" ON "auth_user_groups" ("user_id");

CREATE UNIQUE INDEX "auth_user_groups_user_id_group_id_94350c0c_uniq" ON "auth_user_groups" ("user_id", "group_id");

CREATE INDEX "auth_user_user_permissions_permission_id_1fbb5f2c" ON "auth_user_user_permissions" ("permission_id");

CREATE INDEX "auth_user_user_permissions_user_id_a95ead1b" ON "auth_user_user_permissions" ("user_id");

CREATE UNIQUE INDEX "auth_user_user_permissions_user_id_permission_id_14a6b632_uniq" ON "auth_user_user_permissions" ("user_id", "permission_id");

CREATE INDEX "care_activity_care_ticket_id_fd7cd5a1" ON "care_activity" ("care_ticket_id");

CREATE INDEX "care_activity_conversation_id_eeac405b" ON "care_activity" ("conversation_id");

CREATE INDEX "care_activity_performed_by_42afcac6" ON "care_activity" ("performed_by");

CREATE INDEX "care_activity_student_id_97cb71b3" ON "care_activity" ("student_id");

CREATE INDEX "care_ticket_assigned_to_57fac547" ON "care_ticket" ("assigned_to");

CREATE INDEX "care_ticket_conversation_id_53f00c4a" ON "care_ticket" ("conversation_id");

CREATE INDEX "care_ticket_student_id_56e22769" ON "care_ticket" ("student_id");

CREATE INDEX "class_course_id_c811a92d" ON "class" ("course_id");

CREATE INDEX "class_staff_assigned_by_0a2803aa" ON "class_staff" ("assigned_by");

CREATE INDEX "class_staff_class_id_1a0b5d62" ON "class_staff" ("class_id");

CREATE INDEX "class_staff_staff_id_37296c7d" ON "class_staff" ("staff_id");

CREATE INDEX "consultation_log_lead_id_10d8454a" ON "consultation_log" ("lead_id");

CREATE INDEX "consultation_log_performed_by_c8b0b669" ON "consultation_log" ("performed_by");

CREATE INDEX "consultation_log_revision_consultation_log_id_2ef3ad11" ON "consultation_log_revision" ("consultation_log_id");

CREATE INDEX "consultation_log_revision_edited_by_f93256f7" ON "consultation_log_revision" ("edited_by");

CREATE INDEX "consultation_log_updated_by_c581f920" ON "consultation_log" ("updated_by");

CREATE INDEX "conversation_assigned_to_33c836f3" ON "conversation" ("assigned_to");

CREATE INDEX "conversation_created_by_22d909e4" ON "conversation" ("created_by");

CREATE INDEX "conversation_student_id_d0a4048c" ON "conversation" ("student_id");

CREATE INDEX "django_admin_log_content_type_id_c4bce8eb" ON "django_admin_log" ("content_type_id");

CREATE INDEX "django_admin_log_user_id_c564eba6" ON "django_admin_log" ("user_id");

CREATE UNIQUE INDEX "django_content_type_app_label_model_76bd3d3b_uniq" ON "django_content_type" ("app_label", "model");

CREATE INDEX "django_session_expire_date_a5c62663" ON "django_session" ("expire_date");

CREATE INDEX "enrollment_class_id_cfad9593" ON "enrollment" ("class_id");

CREATE INDEX "enrollment_confirmed_by_6ec12644" ON "enrollment" ("confirmed_by");

CREATE INDEX "enrollment_course_id_82c44e2e" ON "enrollment" ("course_id");

CREATE INDEX "enrollment_student_id_75934c6f" ON "enrollment" ("student_id");

CREATE INDEX "facebook_inbound_message_acknowledged_by_c838ab71" ON "facebook_inbound_message" ("acknowledged_by");

CREATE INDEX "facebook_inbound_message_conversation_id_e0eb5a11" ON "facebook_inbound_message" ("conversation_id");

CREATE INDEX "facebook_inbound_message_linked_lead_id_4a55ac11" ON "facebook_inbound_message" ("linked_lead_id");

CREATE INDEX "facebook_inbound_message_linked_student_id_29525107" ON "facebook_inbound_message" ("linked_student_id");

CREATE INDEX "facebook_inbound_message_sender_id_811bafb8" ON "facebook_inbound_message" ("sender_id");

CREATE INDEX "facebook_outbound_message_linked_lead_id_37c50787" ON "facebook_outbound_message" ("linked_lead_id");

CREATE INDEX "facebook_outbound_message_linked_student_id_a559a143" ON "facebook_outbound_message" ("linked_student_id");

CREATE INDEX "facebook_outbound_message_recipient_psid_b15f0f57" ON "facebook_outbound_message" ("recipient_psid");

CREATE INDEX "facebook_outbound_message_reply_to_id_edd64dd4" ON "facebook_outbound_message" ("reply_to_id");

CREATE INDEX "facebook_outbound_message_sent_by_6d09b659" ON "facebook_outbound_message" ("sent_by");

CREATE INDEX "facebook_webhook_event_sender_psid_fc937d1e" ON "facebook_webhook_event" ("sender_psid");

CREATE INDEX "feedback_created_by_8821abbf" ON "feedback" ("created_by");

CREATE INDEX "feedback_enrollment_id_73292102" ON "feedback" ("enrollment_id");

CREATE INDEX "feedback_reviewed_by_ce74cc2e" ON "feedback" ("reviewed_by");

CREATE INDEX "feedback_submission_id_061c57e7" ON "feedback" ("submission_id");

CREATE INDEX "ix_assess_teacher_status" ON "placement_assessment" ("assigned_teacher", "assessment_status");

CREATE INDEX "ix_lead_status" ON "lead" ("lead_status");

CREATE INDEX "lead_assigned_to_13cfcc2d" ON "lead" ("assigned_to");

CREATE INDEX "lead_phone_7b02c853" ON "lead" ("phone");

CREATE INDEX "lesson_course_id_0cde9fbb" ON "lesson" ("course_id");

CREATE INDEX "message_conversation_id_87e8709d" ON "message" ("conversation_id");

CREATE INDEX "message_sender_id_a2a2e825" ON "message" ("sender_id");

CREATE INDEX "placement_assessment_assigned_teacher_2220fc5d" ON "placement_assessment" ("assigned_teacher");

CREATE INDEX "placement_assessment_evaluated_by_12e9c08c" ON "placement_assessment" ("evaluated_by");

CREATE INDEX "placement_assessment_history_assessment_id_6b835f66" ON "placement_assessment_history" ("assessment_id");

CREATE INDEX "placement_assessment_history_performed_by_1db81c19" ON "placement_assessment_history" ("performed_by");

CREATE INDEX "placement_assessment_lead_id_01fcb343" ON "placement_assessment" ("lead_id");

CREATE INDEX "placement_assessment_recommended_course_id_8cc29c8e" ON "placement_assessment" ("recommended_course_id");

CREATE INDEX "placement_assessment_requested_by_53011972" ON "placement_assessment" ("requested_by");

CREATE INDEX "pronunciation_error_created_by_a9f07b09" ON "pronunciation_error" ("created_by");

CREATE INDEX "pronunciation_history_student_pronunciation_error_id_95170eac" ON "pronunciation_history" ("student_pronunciation_error_id");

CREATE INDEX "pronunciation_history_updated_by_44ddd350" ON "pronunciation_history" ("updated_by");

CREATE INDEX "session_class_id_f73776a3" ON "session" ("class_id");

CREATE INDEX "session_lesson_id_ae7d8566" ON "session" ("lesson_id");

CREATE INDEX "student_phone_dbf52e3f" ON "student" ("phone");

CREATE INDEX "student_pronunciation_error_identified_by_688a1660" ON "student_pronunciation_error" ("identified_by");

CREATE INDEX "student_pronunciation_error_pronunciation_error_id_e11c5e6a" ON "student_pronunciation_error" ("pronunciation_error_id");

CREATE INDEX "student_pronunciation_error_pronunciation_profile_id_f958ef59" ON "student_pronunciation_error" ("pronunciation_profile_id");

CREATE INDEX "student_pronunciation_error_source_submission_id_167dfed5" ON "student_pronunciation_error" ("source_submission_id");

CREATE INDEX "student_pronunciation_profile_confirmed_by_68a68cfe" ON "student_pronunciation_profile" ("confirmed_by");

CREATE INDEX "submission_recipient_id_2aebf071" ON "submission" ("recipient_id");

CREATE INDEX "ticket_history_care_ticket_id_7c3971ea" ON "ticket_history" ("care_ticket_id");

CREATE INDEX "ticket_history_changed_by_1f9ace74" ON "ticket_history" ("changed_by");

CREATE INDEX "ticket_history_new_assigned_to_9c67058d" ON "ticket_history" ("new_assigned_to");

CREATE INDEX "ticket_history_old_assigned_to_4f96e8de" ON "ticket_history" ("old_assigned_to");

CREATE UNIQUE INDEX "uq_assess_open_per_lead_teacher" ON "placement_assessment" ("lead_id", "assigned_teacher") WHERE "assessment_status" IN ('PENDING', 'ACCEPTED', 'IN_PROGRESS');

CREATE UNIQUE INDEX "uq_class_staff_active_assignment" ON "class_staff" ("class_id", "staff_id", "assignment_role") WHERE "assignment_status" = 'ACTIVE';

CREATE UNIQUE INDEX "uq_enrollment_one_active_per_student" ON "enrollment" ("student_id") WHERE "enrollment_status" = 'ACTIVE';

CREATE UNIQUE INDEX "uq_enrollment_student_class_not_cancelled" ON "enrollment" ("student_id", "class_id") WHERE ("class_id" IS NOT NULL AND NOT ("enrollment_status" = 'CANCELLED'));

CREATE UNIQUE INDEX "uq_student_pron_error_one_open" ON "student_pronunciation_error" ("pronunciation_profile_id", "pronunciation_error_id") WHERE NOT ("current_status" = 'IMPROVED');

CREATE UNIQUE INDEX "uq_submission_one_final_per_recipient" ON "submission" ("recipient_id") WHERE "is_final";
