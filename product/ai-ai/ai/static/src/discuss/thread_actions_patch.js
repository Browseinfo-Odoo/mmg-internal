import { patch } from "@web/core/utils/patch";
import { threadActionsInternal } from "@mail/core/common/thread_actions";

const ALLOWED_THREAD_ACTIONS_IN_AI_CHAT = new Set(["close", "fold-chat-window", "expand-discuss"]);

patch(threadActionsInternal, {
    condition(component, id, action) {
        if (component.thread?.channel_type === "ai_chat" && !ALLOWED_THREAD_ACTIONS_IN_AI_CHAT.has(id)) {
            return false;
        }
        return super.condition(component, id, action);
    },
});
