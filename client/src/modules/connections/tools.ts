// The tools of each connected app that an agent can get. We chose the ones people really use.
// Each group follows one switch in Settings, which says if agents ask first. Here is only who has which tool.
// Contract: shared/tools.json (tools.test.ts compares them)

/** read: always allowed. The others are the names of their settings. */
export type ToolKind = "read" | "drafts" | "edits" | "send" | "delete";
export type ToolGroup = {
  title: string;
  kind: ToolKind;
  /** its name, and what the user reads */
  tools: Record<string, string>;
};

export const APP_TOOLS: Record<string, ToolGroup[]> = {
  gmail: [
    {
      title: "Read",
      kind: "read",
      tools: {
        gmail_search: "Find emails",
        gmail_read: "Open an email",
        gmail_read_thread: "Open a conversation",
        gmail_get_attachment: "Open an attachment",
        gmail_list_drafts: "List drafts",
        gmail_read_draft: "Open a draft",
        gmail_list_labels: "List labels",
        gmail_find_contact: "Find a contact",
      },
    },
    {
      title: "Draft",
      kind: "drafts",
      tools: {
        gmail_draft: "Write a draft",
        gmail_edit_draft: "Change a draft",
      },
    },
    {
      title: "Send",
      kind: "send",
      tools: {
        gmail_send: "Send an email",
        gmail_reply: "Reply to a conversation",
        gmail_forward: "Forward an email",
        gmail_send_draft: "Send a draft",
      },
    },
    {
      title: "Organise",
      kind: "edits",
      tools: {
        gmail_label: "Label, archive or mark an email as read",
        gmail_label_thread: "Label or archive a conversation",
        gmail_label_many: "Label or archive many emails at once",
        gmail_create_label: "Create a label",
      },
    },
    {
      title: "Delete",
      kind: "delete",
      tools: {
        gmail_trash: "Move an email to trash",
        gmail_trash_thread: "Move a conversation to trash",
        gmail_delete_draft: "Delete a draft",
      },
    },
  ],
  notion: [
    {
      title: "Read",
      kind: "read",
      tools: {
        notion_search: "Find pages and databases",
        notion_read: "Open a page",
        notion_list_blocks: "List the blocks of a page",
        notion_read_database: "Open a database",
        notion_find_rows: "Find rows in a database",
        notion_read_row: "Open a row",
        notion_read_comments: "Read comments",
        notion_list_people: "List people",
      },
    },
    {
      title: "Pages",
      kind: "edits",
      tools: {
        notion_create_page: "Create a page",
        notion_add_to_page: "Add to a page",
        notion_edit_block: "Edit a block",
        notion_rewrite_page: "Rewrite a page",
        notion_move_page: "Move a page",
        notion_copy_page: "Copy a page",
      },
    },
    {
      title: "Databases",
      kind: "edits",
      tools: {
        notion_create_database: "Create a database",
        notion_add_row: "Add a row",
        notion_update_row: "Update a row",
        notion_upsert_rows: "Add or update many rows",
      },
    },
    {
      title: "Comments",
      kind: "send",
      tools: {
        notion_comment: "Write a comment",
      },
    },
    {
      title: "Delete",
      kind: "delete",
      tools: {
        notion_delete_page: "Move a page to trash",
        notion_delete_block: "Delete a block",
      },
    },
  ],
};

/** Agent and app -> the tools that are on. An app that is missing was never changed. */
export type SavedTools = Record<string, string[]>;

export const toolsOf = (app: string) =>
  (APP_TOOLS[app] ?? []).flatMap((group) => Object.keys(group.tools));

/** What an agent has until the user changes it: the Manager everything but deleting, the others nothing.
 *  server/policy (rules.rs) and agent/agents/shared/tools follow the same rule. */
export const startTools = (role: string, app: string) =>
  role === "Manager"
    ? (APP_TOOLS[app] ?? [])
        .filter((group) => group.kind !== "delete")
        .flatMap((group) => Object.keys(group.tools))
    : [];

/** What the user reads for a tool of an app: "Find emails". */
export const toolName = (tool: string) => {
  for (const group of Object.values(APP_TOOLS).flat())
    if (group.tools[tool]) return group.tools[tool];
};
