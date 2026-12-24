import { Record } from "@mail/core/common/record";

export class AIPromptButton extends Record {
    static _name = "ai.prompt.button";
    static id = "id";

    thread_id = Record.one("Thread", { inverse: "ai_prompt_buttons" });
}

AIPromptButton.register();
