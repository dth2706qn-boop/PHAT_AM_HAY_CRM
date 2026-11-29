# Danh sách PK / FK / UNIQUE / CHECK (đọc từ SQLite sau migration)

| Bảng | Loại | Tên ràng buộc | Cột | Tham chiếu / Điều kiện |
|---|---|---|---|---|
| lead | PK | __primary__ | lead_id | |
| lead | CHECK | ck_lead_lead_source_valid | lead_source | xem schema.sql |
| lead | CHECK | ck_lead_lead_status_valid | lead_status | xem schema.sql |
| lead | FK | fk_0 | assigned_to | staff.staff_id |
| consultation_log | PK | __primary__ | consultation_log_id | |
| consultation_log | CHECK | ck_consultation_log_channel_valid | channel | xem schema.sql |
| consultation_log | CHECK | ck_consultation_log_interaction_type_valid | interaction_type | xem schema.sql |
| consultation_log | FK | fk_0 | updated_by | staff.staff_id |
| consultation_log | FK | fk_1 | lead_id | lead.lead_id |
| consultation_log | FK | fk_2 | performed_by | staff.staff_id |
| facebook_inbound_message | PK | __primary__ | facebook_message_id | |
| facebook_inbound_message | UNIQUE | __unnamed_constraint_1__ | external_message_id | |
| facebook_inbound_message | CHECK | ck_facebook_inbound_message_verification_status_valid | verification_status | xem schema.sql |
| facebook_inbound_message | CHECK | ck_fb_msg_conversation_requires_student | conversation_id, linked_student_id | xem schema.sql |
| facebook_inbound_message | CHECK | ck_fb_msg_inquiry_type_valid | inquiry_type, inquiry_type | xem schema.sql |
| facebook_inbound_message | CHECK | ck_fb_msg_not_both_lead_student | linked_lead_id, linked_student_id | xem schema.sql |
| facebook_inbound_message | CHECK | ck_fb_msg_status_matches_link | linked_lead_id, verification_status, linked_student_id, verification_status, linked_lead_id, linked_student_id, verification_status | xem schema.sql |
| facebook_inbound_message | FK | fk_0 | acknowledged_by | staff.staff_id |
| facebook_inbound_message | FK | fk_1 | linked_lead_id | lead.lead_id |
| facebook_inbound_message | FK | fk_2 | linked_student_id | student.student_id |
| facebook_inbound_message | FK | fk_3 | conversation_id | conversation.conversation_id |
| consultation_log_revision | PK | __primary__ | revision_id | |
| consultation_log_revision | FK | fk_0 | edited_by | staff.staff_id |
| consultation_log_revision | FK | fk_1 | consultation_log_id | consultation_log.consultation_log_id |
| placement_assessment | PK | __primary__ | assessment_id | |
| placement_assessment | CHECK | ck_assess_cancelled_has_time | assessment_status, cancelled_at | xem schema.sql |
| placement_assessment | CHECK | ck_assess_completed_has_result | assessment_status, evaluated_at, evaluated_by, result_sent_at | xem schema.sql |
| placement_assessment | CHECK | ck_assess_english_score_range | english_score, english_score, english_score | xem schema.sql |
| placement_assessment | CHECK | ck_assess_pron_score_range | pronunciation_score, pronunciation_score, pronunciation_score | xem schema.sql |
| placement_assessment | CHECK | ck_placement_assessment_assessment_status_valid | assessment_status | xem schema.sql |
| placement_assessment | FK | fk_0 | requested_by | staff.staff_id |
| placement_assessment | FK | fk_1 | recommended_course_id | course.course_id |
| placement_assessment | FK | fk_2 | lead_id | lead.lead_id |
| placement_assessment | FK | fk_3 | evaluated_by | staff.staff_id |
| placement_assessment | FK | fk_4 | assigned_teacher | staff.staff_id |
| placement_assessment | UNIQUE INDEX | uq_assess_open_per_lead_teacher | lead_id, assigned_teacher | |
| placement_assessment | PARTIAL UNIQUE | uq_assess_open_per_lead_teacher | lead, assigned_teacher | WHERE (AND: ('assessment_status__in', ['PENDING', 'ACCEPTED', 'IN_PROGRESS'])) |
| placement_assessment_history | PK | __primary__ | history_id | |
| placement_assessment_history | CHECK | __unnamed_constraint_1__ | snapshot, snapshot | xem schema.sql |
| placement_assessment_history | CHECK | ck_placement_assessment_history_action_valid | action | xem schema.sql |
| placement_assessment_history | FK | fk_0 | performed_by | staff.staff_id |
| placement_assessment_history | FK | fk_1 | assessment_id | placement_assessment.assessment_id |
| facebook_outbound_message | PK | __primary__ | outbound_id | |
| facebook_outbound_message | UNIQUE | __unnamed_constraint_1__ | external_message_id | |
| facebook_outbound_message | CHECK | ck_facebook_outbound_message_delivery_status_valid | delivery_status | xem schema.sql |
| facebook_outbound_message | CHECK | ck_facebook_outbound_message_send_status_valid | send_status | xem schema.sql |
| facebook_outbound_message | CHECK | ck_facebook_outbound_message_source_valid | source | xem schema.sql |
| facebook_outbound_message | CHECK | ck_fb_out_not_both_lead_student | linked_lead_id, linked_student_id | xem schema.sql |
| facebook_outbound_message | CHECK | ck_fb_out_sent_has_mid | send_status, external_message_id, is_demo | xem schema.sql |
| facebook_outbound_message | FK | fk_0 | sent_by | staff.staff_id |
| facebook_outbound_message | FK | fk_1 | reply_to_id | facebook_inbound_message.facebook_message_id |
| facebook_outbound_message | FK | fk_2 | linked_student_id | student.student_id |
| facebook_outbound_message | FK | fk_3 | linked_lead_id | lead.lead_id |
| facebook_webhook_event | PK | __primary__ | webhook_event_id | |
| facebook_webhook_event | UNIQUE | __unnamed_constraint_1__ | event_key | |
| facebook_webhook_event | CHECK | __unnamed_constraint_2__ | payload, payload | xem schema.sql |
| facebook_webhook_event | CHECK | __unnamed_constraint_3__ | delivery_count | xem schema.sql |
| facebook_webhook_event | CHECK | ck_facebook_webhook_event_process_status_valid | process_status | xem schema.sql |
| student | PK | __primary__ | student_id | |
| student | UNIQUE | __unnamed_constraint_1__ | converted_from_lead_id | |
| student | UNIQUE | __unnamed_constraint_2__ | user_id | |
| student | CHECK | ck_student_contact_preference_valid | contact_preference, contact_preference | xem schema.sql |
| student | CHECK | ck_student_student_status_valid | student_status | xem schema.sql |
| student | FK | fk_0 | user_id | auth_user.id |
| student | FK | fk_1 | converted_from_lead_id | lead.lead_id |
| course | PK | __primary__ | course_id | |
| course | CHECK | __unnamed_constraint_1__ | duration | xem schema.sql |
| course | CHECK | ck_course_category_valid_or_legacy_null | category, category | xem schema.sql |
| course | CHECK | ck_course_course_status_valid | course_status | xem schema.sql |
| course | CHECK | ck_course_duration_positive | duration | xem schema.sql |
| course | CHECK | ck_course_tuition_non_negative | tuition_fee | xem schema.sql |
| lesson | PK | __primary__ | lesson_id | |
| lesson | CHECK | __unnamed_constraint_1__ | lesson_number | xem schema.sql |
| lesson | CHECK | __unnamed_constraint_2__ | estimated_minutes | xem schema.sql |
| lesson | CHECK | ck_lesson_estimated_minutes_positive | estimated_minutes, estimated_minutes | xem schema.sql |
| lesson | CHECK | ck_lesson_lesson_status_valid | lesson_status | xem schema.sql |
| lesson | CHECK | ck_lesson_number_positive | lesson_number | xem schema.sql |
| lesson | FK | fk_0 | course_id | course.course_id |
| lesson | UNIQUE | uq_lesson_course_number | course_id, lesson_number | |
| class | PK | __primary__ | class_id | |
| class | CHECK | __unnamed_constraint_1__ | min_capacity | xem schema.sql |
| class | CHECK | __unnamed_constraint_2__ | max_capacity | xem schema.sql |
| class | CHECK | ck_class_class_status_valid | class_status | xem schema.sql |
| class | CHECK | ck_class_end_after_start | start_date, end_date, end_date, start_date | xem schema.sql |
| class | CHECK | ck_class_max_capacity_at_most_10 | max_capacity | xem schema.sql |
| class | CHECK | ck_class_min_capacity_at_least_5 | min_capacity | xem schema.sql |
| class | CHECK | ck_class_min_le_max | min_capacity, max_capacity | xem schema.sql |
| class | FK | fk_0 | course_id | course.course_id |
| enrollment | PK | __primary__ | enrollment_id | |
| enrollment | CHECK | ck_enrollment_active_requires_class | class_id, enrollment_status | xem schema.sql |
| enrollment | CHECK | ck_enrollment_confirmed_has_confirmer | enrollment_status, confirmed_at, confirmed_by | xem schema.sql |
| enrollment | CHECK | ck_enrollment_enrollment_status_valid | enrollment_status | xem schema.sql |
| enrollment | CHECK | ck_enrollment_payment_status_valid | payment_status | xem schema.sql |
| enrollment | CHECK | ck_enrollment_tuition_non_negative | tuition_fee | xem schema.sql |
| enrollment | FK | fk_0 | student_id | student.student_id |
| enrollment | FK | fk_1 | course_id | course.course_id |
| enrollment | FK | fk_2 | confirmed_by | staff.staff_id |
| enrollment | FK | fk_3 | class_id | class.class_id |
| enrollment | UNIQUE INDEX | uq_enrollment_one_active_per_student | student_id | |
| enrollment | UNIQUE INDEX | uq_enrollment_student_class_not_cancelled | student_id, class_id | |
| enrollment | PARTIAL UNIQUE | uq_enrollment_one_active_per_student | student | WHERE (AND: ('enrollment_status', 'ACTIVE')) |
| enrollment | PARTIAL UNIQUE | uq_enrollment_student_class_not_cancelled | student, class_obj | WHERE (AND: ('class_obj__isnull', False), (NOT (AND: ('enrollment_status', 'CANCELLED')))) |
| class_staff | PK | __primary__ | class_staff_id | |
| class_staff | CHECK | ck_class_staff_assignment_role_valid | assignment_role | xem schema.sql |
| class_staff | CHECK | ck_class_staff_assignment_status_valid | assignment_status | xem schema.sql |
| class_staff | FK | fk_0 | staff_id | staff.staff_id |
| class_staff | FK | fk_1 | class_id | class.class_id |
| class_staff | FK | fk_2 | assigned_by | staff.staff_id |
| class_staff | UNIQUE INDEX | uq_class_staff_active_assignment | class_id, staff_id, assignment_role | |
| class_staff | PARTIAL UNIQUE | uq_class_staff_active_assignment | class_obj, staff, assignment_role | WHERE (AND: ('assignment_status', 'ACTIVE')) |
| session | PK | __primary__ | session_id | |
| session | CHECK | __unnamed_constraint_1__ | session_number | xem schema.sql |
| session | CHECK | ck_session_end_after_start | end_time, start_time | xem schema.sql |
| session | CHECK | ck_session_number_positive | session_number | xem schema.sql |
| session | CHECK | ck_session_session_status_valid | session_status | xem schema.sql |
| session | FK | fk_0 | lesson_id | lesson.lesson_id |
| session | FK | fk_1 | class_id | class.class_id |
| session | UNIQUE | uq_session_class_number | class_id, session_number | |
| attendance | PK | __primary__ | attendance_id | |
| attendance | CHECK | ck_attendance_attendance_status_valid | attendance_status | xem schema.sql |
| attendance | FK | fk_0 | session_id | session.session_id |
| attendance | FK | fk_1 | enrollment_id | enrollment.enrollment_id |
| attendance | FK | fk_2 | recorded_by | staff.staff_id |
| attendance | UNIQUE | uq_attendance_session_enrollment | session_id, enrollment_id | |
| assignment | PK | __primary__ | assignment_id | |
| assignment | CHECK | __unnamed_constraint_1__ | max_attempts | xem schema.sql |
| assignment | CHECK | ck_assignment_assignment_status_valid | assignment_status | xem schema.sql |
| assignment | CHECK | ck_assignment_due_after_assigned | due_at, due_at, assigned_at | xem schema.sql |
| assignment | CHECK | ck_assignment_max_attempts_positive | max_attempts, max_attempts | xem schema.sql |
| assignment | FK | fk_0 | session_id | session.session_id |
| assignment | FK | fk_1 | lesson_id | lesson.lesson_id |
| assignment | FK | fk_2 | created_by | staff.staff_id |
| assignment | FK | fk_3 | class_id | class.class_id |
| assignment_recipient | PK | __primary__ | recipient_id | |
| assignment_recipient | CHECK | ck_assignment_recipient_recipient_status_valid | recipient_status | xem schema.sql |
| assignment_recipient | FK | fk_0 | enrollment_id | enrollment.enrollment_id |
| assignment_recipient | FK | fk_1 | assignment_id | assignment.assignment_id |
| assignment_recipient | UNIQUE | uq_recipient_assignment_enrollment | assignment_id, enrollment_id | |
| submission | PK | __primary__ | submission_id | |
| submission | CHECK | ck_submission_has_content | file_url, file_url, file_url, submission_content, submission_content, submission_content | xem schema.sql |
| submission | CHECK | ck_submission_submission_status_valid | submission_status | xem schema.sql |
| submission | FK | fk_0 | recipient_id | assignment_recipient.recipient_id |
| submission | UNIQUE INDEX | uq_submission_one_final_per_recipient | recipient_id | |
| submission | PARTIAL UNIQUE | uq_submission_one_final_per_recipient | recipient | WHERE (AND: ('is_final', True)) |
| feedback | PK | __primary__ | feedback_id | |
| feedback | CHECK | ck_feedback_feedback_status_valid | feedback_status | xem schema.sql |
| feedback | CHECK | ck_feedback_feedback_type_valid | feedback_type | xem schema.sql |
| feedback | CHECK | ck_feedback_reviewed_has_reviewer | feedback_status, reviewed_at, reviewed_by | xem schema.sql |
| feedback | CHECK | ck_feedback_score_range | score, score, score | xem schema.sql |
| feedback | CHECK | ck_feedback_type_matches_submission | feedback_type, submission_id, feedback_type, submission_id | xem schema.sql |
| feedback | FK | fk_0 | submission_id | submission.submission_id |
| feedback | FK | fk_1 | reviewed_by | staff.staff_id |
| feedback | FK | fk_2 | enrollment_id | enrollment.enrollment_id |
| feedback | FK | fk_3 | created_by | staff.staff_id |
| pronunciation_error | PK | __primary__ | pronunciation_error_id | |
| pronunciation_error | UNIQUE | __unnamed_constraint_1__ | error_code | |
| pronunciation_error | CHECK | ck_pronunciation_error_category_valid | error_category, error_category | xem schema.sql |
| pronunciation_error | CHECK | ck_pronunciation_error_error_status_valid | error_status | xem schema.sql |
| pronunciation_error | FK | fk_0 | created_by | staff.staff_id |
| student_pronunciation_profile | PK | __primary__ | pronunciation_profile_id | |
| student_pronunciation_profile | UNIQUE | __unnamed_constraint_1__ | student_id | |
| student_pronunciation_profile | CHECK | ck_pron_profile_confirmation_consistent | confirmed_at, confirmed_by, confirmed_at, confirmed_by | xem schema.sql |
| student_pronunciation_profile | FK | fk_0 | student_id | student.student_id |
| student_pronunciation_profile | FK | fk_1 | confirmed_by | staff.staff_id |
| student_pronunciation_error | PK | __primary__ | student_pronunciation_error_id | |
| student_pronunciation_error | CHECK | ck_student_pronunciation_error_current_status_valid | current_status | xem schema.sql |
| student_pronunciation_error | FK | fk_0 | pronunciation_profile_id | student_pronunciation_profile.pronunciation_profile_id |
| student_pronunciation_error | FK | fk_1 | source_submission_id | submission.submission_id |
| student_pronunciation_error | FK | fk_2 | pronunciation_error_id | pronunciation_error.pronunciation_error_id |
| student_pronunciation_error | FK | fk_3 | identified_by | staff.staff_id |
| student_pronunciation_error | UNIQUE INDEX | uq_student_pron_error_one_open | pronunciation_profile_id, pronunciation_error_id | |
| student_pronunciation_error | PARTIAL UNIQUE | uq_student_pron_error_one_open | pronunciation_profile, pronunciation_error | WHERE (NOT (AND: ('current_status', 'IMPROVED'))) |
| pronunciation_history | PK | __primary__ | pronunciation_history_id | |
| pronunciation_history | CHECK | ck_pron_history_valid_transition | new_status, old_status, new_status, old_status, new_status, old_status | xem schema.sql |
| pronunciation_history | CHECK | ck_pronunciation_history_new_status_valid | new_status | xem schema.sql |
| pronunciation_history | FK | fk_0 | student_pronunciation_error_id | student_pronunciation_error.student_pronunciation_error_id |
| pronunciation_history | FK | fk_1 | updated_by | staff.staff_id |
| conversation | PK | __primary__ | conversation_id | |
| conversation | CHECK | __unnamed_constraint_1__ | read_cursors, read_cursors | xem schema.sql |
| conversation | CHECK | ck_conversation_channel_valid | channel | xem schema.sql |
| conversation | CHECK | ck_conversation_closed_at_consistent | closed_at, conversation_status, closed_at, conversation_status | xem schema.sql |
| conversation | CHECK | ck_conversation_conversation_status_valid | conversation_status | xem schema.sql |
| conversation | CHECK | ck_conversation_conversation_type_valid | conversation_type | xem schema.sql |
| conversation | FK | fk_0 | assigned_to | staff.staff_id |
| conversation | FK | fk_1 | student_id | student.student_id |
| conversation | FK | fk_2 | created_by | staff.staff_id |
| message | PK | __primary__ | message_id | |
| message | CHECK | ck_message_has_content_or_attachment | content, content, content, attachment_url, attachment_url, attachment_url | xem schema.sql |
| message | CHECK | ck_message_message_status_valid | message_status | xem schema.sql |
| message | CHECK | ck_message_message_type_valid | message_type | xem schema.sql |
| message | FK | fk_0 | sender_id | auth_user.id |
| message | FK | fk_1 | conversation_id | conversation.conversation_id |
| care_ticket | PK | __primary__ | care_ticket_id | |
| care_ticket | CHECK | ck_care_ticket_priority_valid | priority | xem schema.sql |
| care_ticket | CHECK | ck_care_ticket_resolved_at_consistent | resolved_at, ticket_status, resolved_at, ticket_status | xem schema.sql |
| care_ticket | CHECK | ck_care_ticket_ticket_category_valid | ticket_category | xem schema.sql |
| care_ticket | CHECK | ck_care_ticket_ticket_status_valid | ticket_status | xem schema.sql |
| care_ticket | FK | fk_0 | conversation_id | conversation.conversation_id |
| care_ticket | FK | fk_1 | student_id | student.student_id |
| care_ticket | FK | fk_2 | assigned_to | staff.staff_id |
| ticket_history | PK | __primary__ | ticket_history_id | |
| ticket_history | CHECK | ck_ticket_history_new_status_valid | new_status | xem schema.sql |
| ticket_history | FK | fk_0 | old_assigned_to | staff.staff_id |
| ticket_history | FK | fk_1 | new_assigned_to | staff.staff_id |
| ticket_history | FK | fk_2 | changed_by | staff.staff_id |
| ticket_history | FK | fk_3 | care_ticket_id | care_ticket.care_ticket_id |
| care_activity | PK | __primary__ | care_activity_id | |
| care_activity | CHECK | ck_care_activity_activity_type_valid | activity_type | xem schema.sql |
| care_activity | FK | fk_0 | conversation_id | conversation.conversation_id |
| care_activity | FK | fk_1 | care_ticket_id | care_ticket.care_ticket_id |
| care_activity | FK | fk_2 | student_id | student.student_id |
| care_activity | FK | fk_3 | performed_by | staff.staff_id |
| staff | PK | __primary__ | staff_id | |
| staff | UNIQUE | __unnamed_constraint_1__ | staff_code | |
| staff | UNIQUE | __unnamed_constraint_2__ | user_id | |
| staff | CHECK | ck_staff_staff_status_valid | staff_status | xem schema.sql |
| staff | CHECK | ck_staff_staff_type_valid | staff_type | xem schema.sql |
| staff | FK | fk_0 | user_id | auth_user.id |
