import { useRef, useState, type FormEvent } from "react";
import {
  useAddMember,
  useMembers,
  useRemoveMember,
  useUpdateMember,
} from "@/api/hooks";
import type { Member, ResearchGroupRole } from "@/api/types";
import { asCurie, bareOrcid, signedInUser } from "@/identity";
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
  ModalText,
  ModalTitle,
} from "@/styles/elements";

const ROLES: ResearchGroupRole[] = ["member", "admin"];

const roleLabel = (role: ResearchGroupRole) =>
  role === "admin" ? "Admin" : "Member";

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
 *
 * The response carries each membership's ORCID but not the person's name, so
 * rows fall back to the identifier. `name` is read as optional, and names
 * appear on their own once the field is served.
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
  const [orcid, setOrcid] = useState("");
  const [role, setRole] = useState<ResearchGroupRole>("member");
  const [title, setTitle] = useState("");
  const [removing, setRemoving] = useState<Member | null>(null);
  const [editing, setEditing] = useState<Member | null>(null);
  const titleInput = useRef<HTMLInputElement>(null);

  const { data: members = [] } = useMembers(groupId);
  const addMember = useAddMember(groupId);
  const updateMember = useUpdateMember(groupId);
  const removeMember = useRemoveMember(groupId);
  const saving = editing ? updateMember : addMember;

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
    setOrcid("");
    setRole("member");
    setTitle("");
  };

  const close = () => {
    clearForm();
    onClose();
  };

  const startEditing = (member: Member) => {
    addMember.reset();
    updateMember.reset();
    setEditing(member);
    setOrcid(bareOrcid(member.member));
    setRole(member.role);
    setTitle(member.title ?? "");
    titleInput.current?.focus();
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (editing) {
      updateMember.mutate(
        { memberId: editing.id, role, title },
        { onSuccess: clearForm },
      );
      return;
    }
    addMember.mutate(
      { member: asCurie(bareOrcid(orcid.trim())), role, title },
      {
        onSuccess: () => {
          setOrcid("");
          setTitle("");
        },
      },
    );
  };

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
                    : "Enter an ORCID and choose a role, and optionally what they do in the lab. Their name appears once they have signed in."}
                </ModalText>
                <MembersAdd onSubmit={submit}>
                  <ModalInput
                    value={orcid}
                    onChange={(e) => setOrcid(e.target.value)}
                    readOnly={editing !== null}
                    required
                    placeholder="e.g. 0000-0002-1825-0097"
                    aria-label="ORCID"
                  />
                  <ModalInput
                    ref={titleInput}
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    maxLength={200}
                    placeholder="Title, e.g. PI"
                    aria-label="Title"
                  />
                  <ModalSelect
                    value={role}
                    onChange={(e) => setRole(e.target.value as ResearchGroupRole)}
                    aria-label="Role"
                  >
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
                {saving.error && (
                  <ModalText role="alert">{saving.error.message}</ModalText>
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
