"use client";

import { backendFetch } from "@/lib/api/client";
import type { MembershipSummary, MemberType } from "@/types/membership";
import DataTable from "@/components/ui/DataTable";
import { usePagedQuery } from "@/hooks/usePagedQuery";
import { useState } from "react";
import {
  Button,
  Dialog,
  DialogActions,
  DialogTitle,
  FormControl,
  InputLabel,
  MenuItem,
  Select,
  Typography,
} from "@mui/material";
import useSWR from "swr";
import MemberTypes from "./MembershipTypeConfig";
import MemberStatusChip from "@/components/features/membership/MemberStatusChip";
import ApplicationManagement from "./ApplicationManagement";
// import MembershipConfigForm from "./MembershipConfig";
import { useAddError } from "@/components/layout/ErrorContext";

export default function Page() {
  return (
    <>
      <Typography variant={"h4"}>Memberships</Typography>
      {/* <Typography variant={"h5"}>Config</Typography>
      <MembershipConfigForm /> */}
      <Typography variant={"h5"}>Member Types</Typography>
      <MemberTypes />
      <Typography variant={"h5"}>Pending Applications</Typography>
      <ApplicationManagement />
      <Typography variant={"h5"}>Members</Typography>
      <MembershipList />
    </>
  );
}

function MembershipList() {
  const [memberType, setMemberType] = useState("");
  const [active, setActive] = useState("");
  const [overdue, setOverdue] = useState("");
  const [deactivating, setDeactivating] = useState<MembershipSummary>();
  const addError = useAddError();

  // Query the member types API
  const { data: memberTypes } = useSWR<MemberType[]>(
    "/membership/member_type",
    backendFetch,
  );
  // Query the memberships API
  const query = usePagedQuery<MembershipSummary>(
    "/membership/admin/members",
    { member_type: memberType, active, overdue },
    { sort: "name" },
  );

  async function deactivate(member: MembershipSummary) {
    await backendFetch(`/membership/member/${member.user_id}/deactivate`, {
      method: "POST",
    })
      .then(query.refresh)
      .catch(addError);
    setDeactivating(undefined);
  }

  // Return the membership list
  return (
    <>
      {deactivating && (
        <Dialog open={true} onClose={() => setDeactivating(undefined)}>
          <DialogTitle>
            Deactivate {deactivating.display_name}&apos;s membership?
          </DialogTitle>
          <DialogActions>
            <Button onClick={() => setDeactivating(undefined)}>Cancel</Button>
            <Button
              variant="contained"
              color="error"
              onClick={() => deactivate(deactivating)}
            >
              Deactivate
            </Button>
          </DialogActions>
        </Dialog>
      )}
      <div className="flex flex-wrap gap-4 mb-4">
        <FormControl size="small" sx={{ minWidth: 180 }}>
          <InputLabel id="membership-type-label">Member type</InputLabel>
          <Select
            labelId="membership-type-label"
            id="membership-type"
            label="Member type"
            value={memberType}
            onChange={(event) => setMemberType(event.target.value)}
          >
            <MenuItem value="">All types</MenuItem>
            {(memberTypes ?? []).map((type) => (
              <MenuItem key={type.id} value={type.id}>
                {type.name}
              </MenuItem>
            ))}
          </Select>
        </FormControl>
        <FormControl size="small" sx={{ minWidth: 160 }}>
          <InputLabel id="membership-active-label">Active status</InputLabel>
          <Select
            labelId="membership-active-label"
            id="membership-active"
            label="Active status"
            value={active}
            onChange={(event) => setActive(event.target.value)}
          >
            <MenuItem value="">All statuses</MenuItem>
            <MenuItem value="true">Active</MenuItem>
            <MenuItem value="false">Inactive</MenuItem>
          </Select>
        </FormControl>
        <FormControl size="small" sx={{ minWidth: 160 }}>
          <InputLabel id="membership-overdue-label">Overdue status</InputLabel>
          <Select
            labelId="membership-overdue-label"
            id="membership-overdue"
            label="Overdue status"
            value={overdue}
            onChange={(event) => setOverdue(event.target.value)}
          >
            <MenuItem value="">All</MenuItem>
            <MenuItem value="true">Overdue</MenuItem>
            <MenuItem value="false">Not overdue</MenuItem>
          </Select>
        </FormControl>
      </div>
      <DataTable
        query={query}
        rowKey={(member) => member.email}
        emptyMessage="No matching memberships."
        columns={[
          {
            key: "email",
            label: "Email",
            sortable: true,
            render: (member) => member.email,
          },
          {
            key: "name",
            label: "Display Name",
            sortable: true,
            render: (member) => member.display_name,
          },
          {
            key: "due_date",
            label: "Next Payment Due",
            sortable: true,
            render: (member) => new Date(member.due_date).toLocaleString(),
          },
          {
            key: "member_type",
            label: "Type",
            render: (member) => member.member_type || "<None Selected>",
          },
          {
            key: "status",
            label: "Status",
            render: (member) => (
              <MemberStatusChip
                active={member.active}
                cancelling={member.cancelling}
                dueDate={member.due_date}
              />
            ),
          },
          {
            key: "deactivate",
            label: "",
            render: (member) =>
              member.active && (
                <Button color="error" onClick={() => setDeactivating(member)}>
                  Deactivate
                </Button>
              ),
          },
        ]}
      />
    </>
  );
}
