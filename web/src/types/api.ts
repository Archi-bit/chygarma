export interface Page<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface PublicUser {
  username: string;
  display_name: string;
  bio: string;
  avatar: string | null;
}

export interface Account extends PublicUser {
  email: string;
}

export interface WorkVersion {
  id: string;
  number: number;
  title: string;
  description: string;
  text?: string;
  published_at: string;
  content_hash: string;
}

export type WorkStatus = "draft" | "published" | "archived" | "hidden";
export const workKinds = ["poetry", "prose", "folklore", "essay", "other"] as const;
export type WorkKind = typeof workKinds[number];

export interface Work {
  id: string;
  author: PublicUser;
  language: string;
  genre: string;
  kind: WorkKind;
  status: WorkStatus;
  first_published_at: string | null;
  updated_at: string;
  current_version: WorkVersion | null;
  likes_count: number;
  draft_title?: string | null;
}

export interface WorkDraft {
  title: string;
  description: string;
  text: string;
  language?: string;
  genre?: string;
  kind?: string;
  revision: number;
  metadata_editable: boolean;
}

export interface Language { code: string; name: string; }
export interface Genre { slug: string; name: string; }
export interface WorkType { value: WorkKind; label: string; }

export interface Review {
  id: number;
  work: string;
  author: PublicUser;
  parent: number | null;
  body: string;
  created_at: string;
  updated_at: string;
  replies?: Review[];
}

export type ReviewKind = "author" | "editorial" | "delegated";

export interface TranslationRequest {
  review_kind: ReviewKind;
  id: string;
  work: string;
  work_title: string;
  source_language: string;
  target_language: string;
  vote_count: number;
  voted: boolean;
  can_apply: boolean;
  has_translator: boolean;
  my_application_id: string | null;
  created_at: string;
}

export type TranslationAction = "authorize" | "reject" | "submit" | "request_changes" | "approve" | "revise" | "revoke" | "cancel";

interface TranslationSource {
  id: string;
  work: string;
  source_version: string;
  source_number: number;
  source_title: string;
  source_language: string;
  target_language: string;
  verified_translator: boolean;
  translator: Pick<PublicUser, "username" | "display_name">;
  author: Pick<PublicUser, "username" | "display_name">;
  title: string;
}

export interface Translation extends TranslationSource {
  review_kind: ReviewKind;
  request: string;
  work_title: string;
  source_text: string;
  text: string;
  status: "requested" | "authorized" | "in_progress" | "submitted" | "changes_requested" | "published" | "rejected" | "cancelled";
  review_note: string;
  has_published_version: boolean;
  allowed_actions: (TranslationAction | "edit")[];
  updated_at: string;
}

export interface PublishedTranslation extends TranslationSource {
  source_text: string;
  text: string;
  number: number;
  published_at: string;
  content_hash: string;
  is_current_source: boolean;
}
