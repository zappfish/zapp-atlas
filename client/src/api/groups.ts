import { get, send } from "./client";
import type { Group, Member, ResearchGroupRole } from "./types";

export const fetchGroups = (signal?: AbortSignal) =>
  get<Group[]>("/research-groups", signal);

export const fetchGroup = (groupId: number, signal?: AbortSignal) =>
  get<Group>(`/research-groups/${groupId}`, signal);

export const fetchMembers = (groupId: number, signal?: AbortSignal) =>
  get<Member[]>(`/research-groups/${groupId}/members`, signal);

/** The caller becomes its first admin. */
export const createGroup = (name: string) =>
  send<Group>("POST", "/research-groups", { name });

/** A blank title is stored as none. */
export const addMember = (
  groupId: number,
  member: string,
  role: ResearchGroupRole,
  title: string,
) =>
  send<Member>("POST", `/research-groups/${groupId}/members`, {
    member,
    role,
    title,
  });

/** Changes a member's role and title. A blank title removes it. */
export const updateMember = (
  groupId: number,
  memberId: number,
  role: ResearchGroupRole,
  title: string,
) =>
  send<Member>("PATCH", `/research-groups/${groupId}/members/${memberId}`, {
    role,
    title,
  });

export const removeMember = (groupId: number, memberId: number) =>
  send<null>("DELETE", `/research-groups/${groupId}/members/${memberId}`);
