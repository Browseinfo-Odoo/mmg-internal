import { patch } from "@web/core/utils/patch";

import { _t } from "@web/core/l10n/translation";
import { messageActionsRegistry } from "@mail/core/common/message_actions";
import { unwrapContents } from "@html_editor/utils/dom";
import { setElementContent } from "@web/core/utils/html";

const AI_CHAT_ALLOWED_ACTIONS = new Set([
    "insertToComposer",
    "send-message-direct",
    "log-note-direct",
]);

messageActionsRegistry.add("insertToComposer", {
    condition: (component) =>
        !!component.props.thread?.aiSpecialActions?.insert &&
        component.store.aiInsertButtonTarget &&
        (component.store.aiInsertButtonTarget === component.props.thread.aiChatSource || component.store.env.isSmall) &&
        !component.props.message.isSelfAuthored,
    title: _t("Use this"),
    onClick: (component) => {
        const fragment = document.createDocumentFragment();
        const content_root = document.createElement("span");
        content_root.setAttribute("InsertorId", "AIInsertion");
        setElementContent(content_root, component.props.message.body);
        const paragraphElements = content_root.querySelectorAll("p");
        if (paragraphElements.length === 1) {
            unwrapContents(paragraphElements[0]);
        }
        fragment.appendChild(content_root);
        component.props.thread.aiSpecialActions.insert(fragment);
        if (component.store.env.isSmall) {
            component.props.thread.closeChatWindow();
        }
    },
    sequence: 10,
});

messageActionsRegistry.add("send-message-direct", {
    condition: (component) =>
        !!component.props.thread?.aiSpecialActions?.sendMessage && !component.props.message.isSelfAuthored,
    title: _t("Send as Message"),
    onClick: (component) => component.props.thread.aiSpecialActions.sendMessage(component.props.message.body),
    sequence: 20,
});

messageActionsRegistry.add("log-note-direct", {
    condition: (component) =>
        !!component.props.thread?.aiSpecialActions?.logNote && !component.props.message.isSelfAuthored,
    title: _t("Log as Note"),
    onClick: (component) => component.props.thread.aiSpecialActions.logNote(component.props.message.body),
    sequence: 25,
});

// Hide non-AI actions in ai_chat channels
for (const [id, action] of messageActionsRegistry.getEntries()) {
    if (!AI_CHAT_ALLOWED_ACTIONS.has(id)) {
        patch(action, {
            condition(component) {
                if (component.props.thread?.channel_type === "ai_chat") {
                    return false;
                }
                return super.condition(component);
            },
        });
    }
}
