import { useState } from "react";
import { useForm } from "react-hook-form";
import { ApiError } from "@/api/client";
import {
  useAddMember,
  useMembers,
  useRemoveMember,
  useUpdateMember,
} from "@/api/hooks";
import type { Member, ResearchGroupRole } from "@/api/types";
import { asCurie, bareOrcid, signedInUser, typedOrcid } from "@/identity";
import { showProblems } from "@/problems";
import { schemaDocument } from "@/schema/document";
import { compile } from "@/schema/validation";
import Modal from "@/components/Modal";
import ConfirmDialog from "@/components/ConfirmDialog";
import RowMenu, { RowMenuItem } from "@/components/RowMenu";
import { PencilIcon, TrashIcon, UserIcon } from "@/components/icons";
import {
  MemberAvatar,
  MemberName,
  MemberOrcid,
  MemberRole,
  MemberRow,
  MemberTitle,
  MemberWho,
  MembersAdd,
  MembersDivider,
  MembersList,
  MembersSubhead,
  ModalActions,
  ModalBanded,
  ModalBody,
  ModalFoot,
  ModalHead,
  ModalInput,
  ModalSelect,
  ModalError,
  ModalText,
  ModalTitle,
} from "@/styles/elements";

const ROLES: ResearchGroupRole[] = ["member", "admin"];

const roleLabel = (role: ResearchGroupRole) =>
  role === "admin" ? "Admin" : "Member";

/** The schema's `member` slot. */
const isOrcid = compile<string>(schemaDocument, "ResearchGroupMember/properties/member");

interface MemberValues {
  member: string;
  role: ResearchGroupRole;
  title: string;
}

const EMPTY: MemberValues = { member: "", role: "member", title: "" };

/**
 * Initials from a name. Every ORCID opens with the same digits, so without a
 * name the avatar says nothing and is left blank.
 */
const initials = (member: Member) =>
  member.name
    ?.split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0])
    .join("")
    .toUpperCase() ?? "";

/**
 * A group's members, and for an admin the controls to change them.
 * A row shows the member's name where one is known, and their ORCID otherwise.
 *
 * One form adds a member and edits one: choosing Edit on a row fills it with
 * that member's role and title, and locks the ORCID, which a membership
 * cannot change.
 */
const MembersForm = ({
  groupId,
  open,
  onClose,
}: {
  groupId: number;
  open: boolean;
  onClose: () => void;
}) => {
  const [removing, setRemoving] = useState<Member | null>(null);
  const [editing, setEditing] = useState<Member | null>(null);

  const { data: members = [] } = useMembers(groupId);
  const addMember = useAddMember(groupId);
  const updateMember = useUpdateMember(groupId);
  const removeMember = useRemoveMember(groupId);
  const saving = editing ? updateMember : addMember;
  const {
    register,
    handleSubmit,
    reset,
    resetField,
    setError,
    setFocus,
    formState: { errors },
  } = useForm<MemberValues>({ defaultValues: EMPTY });

  const me = signedInUser();
  const myCurie = me ? asCurie(me.orcid_id) : null;
  // Whoever is signed in reads their own role off the list.
  const isAdmin = members.some(
    (each) => each.member === myCurie && each.role === "admin",
  );

  /** Back to an empty form for adding. */
  const clearForm = () => {
    addMember.reset();
    updateMember.reset();
    setEditing(null);
    reset(EMPTY);
  };

  const close = () => {
    clearForm();
    onClose();
  };

  const startEditing = (member: Member) => {
    addMember.reset();
    updateMember.reset();
    setEditing(member);
    reset({
      member: bareOrcid(member.member),
      role: member.role,
      title: member.title ?? "",
    });
    setFocus("title");
  };

  const refused = (error: Error) => {
    if (error instanceof ApiError) showProblems(setError, error.problems);
  };

  const submit = handleSubmit((values) => {
    if (editing) {
      updateMember.mutate(
        { memberId: editing.id, role: values.role, title: values.title },
        { onSuccess: clearForm, onError: refused },
      );
      return;
    }
    addMember.mutate(
      values,
      {
        onSuccess: () => {
          resetField("member");
          resetField("title");
        },
        onError: refused,
      },
    );
  });

  // A refusal that names its fields is shown by them.
  const isPlaced =
    saving.error instanceof ApiError && saving.error.problems.length > 0;
  const problem =
    errors.member?.message ??
    errors.title?.message ??
    errors.root?.message ??
    (isPlaced ? undefined : saving.error?.message);

  const confirmRemove = () => {
    if (!removing) return;
    removeMember.mutate(removing.id, {
      onSuccess: () => {
        if (editing?.id === removing.id) clearForm();
        setRemoving(null);
      },
    });
  };

  return (
    <>
      <Modal open={open} title="Members" onClose={close} isWide>
        <ModalBanded>
          <ModalHead>
            <ModalTitle>Members</ModalTitle>
            <ModalText>
              Who can see and curate this group&rsquo;s submissions.
            </ModalText>
          </ModalHead>

          <ModalBody>
            <MembersSubhead>Current members ({members.length})</MembersSubhead>
            <MembersList>
              {members.map((member) => (
                <MemberRow key={member.id}>
                  <MemberAvatar aria-hidden="true">
                    {initials(member) || <UserIcon />}
                  </MemberAvatar>
                  <MemberWho>
                    <MemberName>{member.name ?? bareOrcid(member.member)}</MemberName>
                    {member.title && <MemberTitle>{member.title}</MemberTitle>}
                    {member.name && (
                      <MemberOrcid>ORCID: {bareOrcid(member.member)}</MemberOrcid>
                    )}
                  </MemberWho>
                  <MemberRole isAdmin={member.role === "admin"}>
                    {roleLabel(member.role)}
                  </MemberRole>
                  {isAdmin && (
                    <RowMenu label={`Actions for ${bareOrcid(member.member)}`}>
                      <RowMenuItem
                        icon={<PencilIcon />}
                        label="Edit"
                        onClick={() => startEditing(member)}
                      />
                      {/* No self-removal: an admin can drop others, not their
                          own seat, which would leave the group without one. */}
                      {member.member !== myCurie && (
                        <RowMenuItem
                          icon={<TrashIcon />}
                          label="Remove"
                          danger
                          onClick={() => setRemoving(member)}
                        />
                      )}
                    </RowMenu>
                  )}
                </MemberRow>
              ))}
            </MembersList>

            {isAdmin && (
              <>
                <MembersDivider />
                <MembersSubhead>{editing ? "Edit member" : "Add member"}</MembersSubhead>
                <ModalText>
                  {editing
                    ? "Change their role or what they do in the lab. A blank title removes it."
                    : "Enter an ORCID and choose a role, and optionally what they do in the lab."}
                </ModalText>
                <MembersAdd onSubmit={submit}>
                  <ModalInput
                    readOnly={editing !== null}
                    required
                    placeholder="e.g. 0000-0002-1825-0097"
                    aria-label="ORCID"
                    aria-invalid={errors.member ? true : undefined}
                    aria-describedby={errors.member ? "member-problem" : undefined}
                    {...register("member", {
                      setValueAs: typedOrcid,
                      // A value set by `reset` has not been through `setValueAs`.
                      validate: (value) =>
                        isOrcid(typedOrcid(value)) ||
                        "Enter an ORCID, e.g. 0000-0002-1825-0097.",
                    })}
                  />
                  <ModalInput
                    maxLength={200}
                    placeholder="Title, e.g. PI"
                    aria-label="Title"
                    aria-invalid={errors.title ? true : undefined}
                    aria-describedby={errors.title ? "member-problem" : undefined}
                    {...register("title")}
                  />
                  <ModalSelect aria-label="Role" {...register("role")}>
                    {ROLES.map((each) => (
                      <option key={each} value={each}>
                        {roleLabel(each)}
                      </option>
                    ))}
                  </ModalSelect>
                  {editing && (
                    <button
                      className="btn btn--secondary"
                      type="button"
                      onClick={clearForm}
                    >
                      Cancel
                    </button>
                  )}
                  <button
                    className="btn btn--primary"
                    type="submit"
                    disabled={saving.isPending}
                  >
                    {editing
                      ? updateMember.isPending
                        ? "Updating…"
                        : "Update member"
                      : addMember.isPending
                        ? "Adding…"
                        : "Add member"}
                  </button>
                </MembersAdd>
                {problem && (
                  <ModalError id="member-problem" role="alert">
                    {problem}
                  </ModalError>
                )}
              </>
            )}
          </ModalBody>

          <ModalFoot>
            <ModalActions>
              <button className="btn btn--secondary" type="button" onClick={close}>
                Done
              </button>
            </ModalActions>
          </ModalFoot>
        </ModalBanded>
      </Modal>

      <ConfirmDialog
        open={removing !== null}
        title="Remove member"
        message={`Remove ${removing ? bareOrcid(removing.member) : ""} from this group?`}
        isPending={removeMember.isPending}
        error={removeMember.error?.message}
        onConfirm={confirmRemove}
        onClose={() => setRemoving(null)}
      />
    </>
  );
};

export default MembersForm;
