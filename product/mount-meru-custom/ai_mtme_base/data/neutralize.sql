TRUNCATE logger;

ALTER TABLE discuss_channel DROP CONSTRAINT IF EXISTS discuss_channel_from_message_id_fkey;
UPDATE discuss_channel SET from_message_id = NULL WHERE from_message_id IS NOT NULL;
ALTER TABLE discuss_channel_member DROP CONSTRAINT IF EXISTS discuss_channel_member_fetched_message_id_fkey;
ALTER TABLE discuss_channel_member DROP CONSTRAINT IF EXISTS discuss_channel_member_seen_message_id_fkey;
UPDATE discuss_channel_member SET fetched_message_id = NULL, seen_message_id = NULL;
ALTER TABLE mail_compose_message DROP CONSTRAINT IF EXISTS mail_compose_message_parent_id_fkey;
UPDATE mail_compose_message SET parent_id = NULL;
ALTER TABLE mail_link_preview DROP CONSTRAINT IF EXISTS mail_link_preview_message_id_fkey;
TRUNCATE mail_link_preview;

ALTER TABLE mail_mail DROP CONSTRAINT IF EXISTS mail_mail_mail_message_id_fkey;
ALTER TABLE mail_mail_res_partner_rel DROP CONSTRAINT IF EXISTS mail_mail_res_partner_rel_mail_mail_id_fkey;
TRUNCATE mail_mail_res_partner_rel;
ALTER TABLE mail_notification DROP CONSTRAINT IF EXISTS mail_notification_mail_mail_id_fkey;

ALTER TABLE mail_notification_mail_resend_message_rel DROP CONSTRAINT IF EXISTS mail_notification_mail_resend_message_mail_notification_id_fkey;
TRUNCATE mail_notification_mail_resend_message_rel;
ALTER TABLE mail_resend_partner DROP CONSTRAINT IF EXISTS mail_resend_partner_notification_id_fkey;
TRUNCATE mail_resend_partner;
ALTER TABLE sms_resend_recipient DROP CONSTRAINT IF EXISTS sms_resend_recipient_notification_id_fkey;
TRUNCATE sms_resend_recipient;
ALTER TABLE sms_tracker DROP CONSTRAINT IF EXISTS sms_tracker_mail_notification_id_fkey;
TRUNCATE sms_tracker;

TRUNCATE mail_notification;

ALTER TABLE mail_notification_mail_resend_message_rel ADD CONSTRAINT mail_notification_mail_resend_message_mail_notification_id_fkey FOREIGN KEY (mail_notification_id) REFERENCES mail_notification(id) ON DELETE CASCADE;
ALTER TABLE mail_resend_partner ADD CONSTRAINT mail_resend_partner_notification_id_fkey FOREIGN KEY (notification_id) REFERENCES mail_notification(id) ON DELETE CASCADE;
ALTER TABLE sms_resend_recipient ADD CONSTRAINT sms_resend_recipient_notification_id_fkey FOREIGN KEY (notification_id) REFERENCES mail_notification(id) ON DELETE CASCADE;
ALTER TABLE sms_tracker ADD CONSTRAINT sms_tracker_mail_notification_id_fkey FOREIGN KEY (mail_notification_id) REFERENCES mail_notification(id) ON DELETE CASCADE;

TRUNCATE mail_mail;

ALTER TABLE mail_mail_res_partner_rel ADD CONSTRAINT mail_mail_res_partner_rel_mail_mail_id_fkey FOREIGN KEY (mail_mail_id) REFERENCES mail_mail(id) ON DELETE CASCADE;
ALTER TABLE mail_notification ADD CONSTRAINT mail_notification_mail_mail_id_fkey FOREIGN KEY (mail_mail_id) REFERENCES mail_mail(id) ON DELETE CASCADE;

ALTER TABLE mail_message_reaction DROP CONSTRAINT IF EXISTS mail_message_reaction_message_id_fkey;
TRUNCATE mail_message_reaction;
ALTER TABLE mail_message_res_partner_rel DROP CONSTRAINT IF EXISTS mail_message_res_partner_rel_mail_message_id_fkey;
TRUNCATE mail_message_res_partner_rel;
ALTER TABLE mail_message_res_partner_starred_rel DROP CONSTRAINT IF EXISTS mail_message_res_partner_starred_rel_mail_message_id_fkey;
TRUNCATE mail_message_res_partner_starred_rel;
ALTER TABLE mail_message_schedule DROP CONSTRAINT IF EXISTS mail_message_schedule_mail_message_id_fkey;
TRUNCATE mail_message_schedule;
ALTER TABLE mail_message_translation DROP CONSTRAINT IF EXISTS mail_message_translation_message_id_fkey;
TRUNCATE mail_message_translation;
ALTER TABLE mail_notification DROP CONSTRAINT IF EXISTS mail_notification_mail_message_id_fkey;
ALTER TABLE mail_resend_message DROP CONSTRAINT IF EXISTS mail_resend_message_mail_message_id_fkey;

ALTER TABLE mail_notification_mail_resend_message_rel DROP CONSTRAINT IF EXISTS mail_notification_mail_resend_messa_mail_resend_message_id_fkey;
TRUNCATE mail_notification_mail_resend_message_rel;
ALTER TABLE mail_resend_partner DROP CONSTRAINT IF EXISTS mail_resend_partner_resend_wizard_id_fkey;

TRUNCATE mail_resend_message;

ALTER TABLE mail_notification_mail_resend_message_rel ADD CONSTRAINT mail_notification_mail_resend_messa_mail_resend_message_id_fkey FOREIGN KEY (mail_resend_message_id) REFERENCES mail_resend_message(id) ON DELETE CASCADE;
ALTER TABLE mail_resend_partner ADD CONSTRAINT mail_resend_partner_resend_wizard_id_fkey FOREIGN KEY (resend_wizard_id) REFERENCES mail_resend_message(id) ON DELETE CASCADE;

ALTER TABLE mail_tracking_value DROP CONSTRAINT IF EXISTS mail_tracking_value_mail_message_id_fkey;
TRUNCATE mail_tracking_value;
ALTER TABLE message_attachment_rel DROP CONSTRAINT IF EXISTS message_attachment_rel_message_id_fkey;
TRUNCATE message_attachment_rel;
ALTER TABLE rating_rating DROP CONSTRAINT IF EXISTS rating_rating_message_id_fkey;
TRUNCATE rating_rating;
ALTER TABLE sms_resend DROP CONSTRAINT IF EXISTS sms_resend_mail_message_id_fkey;

ALTER TABLE sms_resend_recipient DROP CONSTRAINT IF EXISTS sms_resend_recipient_sms_resend_id_fkey;
TRUNCATE sms_resend_recipient;

TRUNCATE sms_resend;

ALTER TABLE sms_resend_recipient ADD CONSTRAINT sms_resend_recipient_sms_resend_id_fkey FOREIGN KEY (sms_resend_id) REFERENCES sms_resend(id) ON DELETE CASCADE;

ALTER TABLE sms_sms DROP CONSTRAINT IF EXISTS sms_sms_mail_message_id_fkey;
TRUNCATE sms_sms;
ALTER TABLE snailmail_letter DROP CONSTRAINT IF EXISTS snailmail_letter_message_id_fkey;
UPDATE snailmail_letter SET message_id = NULL WHERE message_id IS NOT NULL;
ALTER TABLE snailmail_letter_format_error DROP CONSTRAINT IF EXISTS snailmail_letter_format_error_message_id_fkey;
TRUNCATE snailmail_letter_format_error;

TRUNCATE TABLE mail_message;

ALTER TABLE discuss_channel ADD CONSTRAINT discuss_channel_from_message_id_fkey FOREIGN KEY (from_message_id) REFERENCES mail_message(id) ON DELETE SET NULL;
ALTER TABLE discuss_channel_member ADD CONSTRAINT discuss_channel_member_fetched_message_id_fkey FOREIGN KEY (fetched_message_id) REFERENCES mail_message(id) ON DELETE SET NULL;
ALTER TABLE discuss_channel_member ADD CONSTRAINT discuss_channel_member_seen_message_id_fkey FOREIGN KEY (seen_message_id) REFERENCES mail_message(id) ON DELETE SET NULL;
ALTER TABLE mail_compose_message ADD CONSTRAINT mail_compose_message_parent_id_fkey FOREIGN KEY (parent_id) REFERENCES mail_message(id) ON DELETE SET NULL;
ALTER TABLE mail_link_preview ADD CONSTRAINT mail_link_preview_message_id_fkey FOREIGN KEY (message_id) REFERENCES mail_message(id) ON DELETE CASCADE;
ALTER TABLE mail_mail ADD CONSTRAINT mail_mail_mail_message_id_fkey FOREIGN KEY (mail_message_id) REFERENCES mail_message(id) ON DELETE CASCADE;
ALTER TABLE mail_message_reaction ADD CONSTRAINT mail_message_reaction_message_id_fkey FOREIGN KEY (message_id) REFERENCES mail_message(id) ON DELETE CASCADE;
ALTER TABLE mail_message_res_partner_rel ADD CONSTRAINT mail_message_res_partner_rel_mail_message_id_fkey FOREIGN KEY (mail_message_id) REFERENCES mail_message(id) ON DELETE CASCADE;
ALTER TABLE mail_message_res_partner_starred_rel ADD CONSTRAINT mail_message_res_partner_starred_rel_mail_message_id_fkey FOREIGN KEY (mail_message_id) REFERENCES mail_message(id) ON DELETE CASCADE;
ALTER TABLE mail_message_schedule ADD CONSTRAINT mail_message_schedule_mail_message_id_fkey FOREIGN KEY (mail_message_id) REFERENCES mail_message(id) ON DELETE CASCADE;
ALTER TABLE mail_message_translation ADD CONSTRAINT mail_message_translation_message_id_fkey FOREIGN KEY (message_id) REFERENCES mail_message(id) ON DELETE CASCADE;
ALTER TABLE mail_notification ADD CONSTRAINT mail_notification_mail_message_id_fkey FOREIGN KEY (mail_message_id) REFERENCES mail_message(id) ON DELETE CASCADE;
ALTER TABLE mail_resend_message ADD CONSTRAINT mail_resend_message_mail_message_id_fkey FOREIGN KEY (mail_message_id) REFERENCES mail_message(id) ON DELETE CASCADE;
ALTER TABLE mail_tracking_value ADD CONSTRAINT mail_tracking_value_mail_message_id_fkey FOREIGN KEY (mail_message_id) REFERENCES mail_message(id) ON DELETE CASCADE;
ALTER TABLE message_attachment_rel ADD CONSTRAINT message_attachment_rel_message_id_fkey FOREIGN KEY (message_id) REFERENCES mail_message(id) ON DELETE CASCADE;
ALTER TABLE rating_rating ADD CONSTRAINT rating_rating_message_id_fkey FOREIGN KEY (message_id) REFERENCES mail_message(id) ON DELETE CASCADE;
ALTER TABLE sms_resend ADD CONSTRAINT sms_resend_mail_message_id_fkey FOREIGN KEY (mail_message_id) REFERENCES mail_message(id) ON DELETE CASCADE;
ALTER TABLE sms_sms ADD CONSTRAINT sms_sms_mail_message_id_fkey FOREIGN KEY (mail_message_id) REFERENCES mail_message(id) ON DELETE CASCADE;
ALTER TABLE snailmail_letter ADD CONSTRAINT snailmail_letter_message_id_fkey FOREIGN KEY (message_id) REFERENCES mail_message(id) ON DELETE CASCADE;
ALTER TABLE snailmail_letter_format_error ADD CONSTRAINT snailmail_letter_format_error_message_id_fkey FOREIGN KEY (message_id) REFERENCES mail_message(id) ON DELETE CASCADE;

ALTER TABLE mail_followers_mail_message_subtype_rel DROP CONSTRAINT IF EXISTS mail_followers_mail_message_subtype_rel_mail_followers_id_fkey;
TRUNCATE mail_followers_mail_message_subtype_rel;

TRUNCATE mail_followers;

ALTER TABLE mail_followers_mail_message_subtype_rel ADD CONSTRAINT mail_followers_mail_message_subtype_rel_mail_followers_id_fkey FOREIGN KEY (mail_followers_id) REFERENCES mail_followers(id) ON DELETE CASCADE;

TRUNCATE res_device_log;