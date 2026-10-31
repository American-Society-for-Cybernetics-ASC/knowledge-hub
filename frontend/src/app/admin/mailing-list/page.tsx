"use client";

import {
    Box,
    Button,
    FormControl,
    MenuItem,
    Select,
    Skeleton,
    TextField,
    Typography,
} from "@mui/material";
import { useContext, useState } from "react";
import useSWR from "swr";
import {backendFetch} from "@/lib/api/client";
import { AddErrorContext } from "@/components/layout/ErrorContext";
import {
    addMailingListMember,
    kickMailingListMember,
    MailingList,
    MailingListMember,
    registerMailingList,
} from "@/lib/api/mailingList";

export default function AdminMailingListPage() {
    const addError = useContext(AddErrorContext);

    const[selectedId, setSelectedId] = useState<number | "">("");
    const [email, setEmail] = useState("");
    const[updating, setUpdating] = useState(false);
    const[registerEmail, setRegisterEmail] = useState("");

    const {
        data: mailingLists,
        isLoading: mailingListLoading,
        mutate: refreshMailingLists,
    } = useSWR<MailingList[]>(
        "/mailing-lists/",
        backendFetch,
        {
            onError: addError,
        },
    );

    const {
        data: members,
        isLoading: membersLoading,
        mutate: refreshMembers,
    } = useSWR<MailingListMember[]>(
        selectedId
        ? `/mailing-lists/${selectedId}/members`
        : null,
        backendFetch,
        {
            onError: addError,
        },
    );

    async function handleAddMember() {
        if (!selectedId || !email.trim()) {
            return;
        }

        setUpdating(true);

        try {
            await addMailingListMember(
                selectedId, email.trim(),
            );
            setEmail("");

            await refreshMembers();
        }
        catch(error) {
            if(error instanceof Error) {
                addError(error);
            } else {
                addError("An unexpected error occurred");
            }
        } finally {
            setUpdating(false);
        }
    }

    async function handleRegister() {
        if(!registerEmail.trim()) {
            return;
        }

        setUpdating(true);

        try {
            await registerMailingList(registerEmail.trim());
            setRegisterEmail("");
            await refreshMailingLists();
        } catch (error) {
            if (error instanceof Error) {
                addError(error);
            } else {
                addError("An error occurred");
            }
        } finally {
            setUpdating(false);
        }
    }

    async function handleKickMember(memberEmail: string) {
        if(!selectedId) {
            return;
        }

        setUpdating(true);

        try {
            await kickMailingListMember(selectedId, memberEmail);

            await refreshMembers();
        } catch(error) {
            if(error instanceof Error) {
                addError(error);
            } else {
                addError("An unexpected error occurred");
            }
        } finally {
            setUpdating(false);
        }
    }
    return (
        <Box sx={{ p: 4, maxWidth: 700}}>
            <Typography variant="h4" sx={{ mb: 3}}>
                Mailing Lists
            </Typography>

            <Typography
                variant="body1"
                color="text.secondary"
                sx={{ mb: 3 }}
            >
                Manage mailing list memberships
            </Typography>

            <Box sx={{ mb: 4 }} >
                <Typography variant="h6" sx={{ mb: 2 }}>
                    Register Mailing List
                </Typography>

                <Box
                    sx={{
                        display: "flex",
                        gap: 2,
                    }}
                >
                    <TextField
                        fullWidth
                        type="email"
                        label="Google Group Email"
                        value={registerEmail}
                        onChange={(event) =>
                            setRegisterEmail(event.target.value)
                        }
                        onKeyDown={(event) => {
                            if (event.key === "Enter") {
                                handleRegister();
                            }
                        }}
                    />

                    <Button
                        variant="contained"
                        disabled={updating || !registerEmail.trim()}
                        onClick={handleRegister}
                    >
                        Register
                    </Button>
                </Box>
            </Box>

            {mailingListLoading ? (
                <Skeleton height={60} />
            ) : (
                <FormControl fullWidth sx={{ mb : 4}}>
                    <Select
                        value={selectedId}
                        displayEmpty
                        onChange={(event) => {
                            setSelectedId(event.target.value as number | "");
                        }}
                    >
                        <MenuItem value="">
                            <em>Select a mailing list...</em>
                        </MenuItem>

                        {(mailingLists || []).map((mailingList: MailingList) => (
                            <MenuItem
                                key={mailingList.mailing_list_id}
                                value={
                                    mailingList.mailing_list_id ?? ""
                                }
                            >
                                {mailingList.name}
                            </MenuItem>
                        ))}
                    </Select>
                </FormControl>
            )}

            {selectedId && (
                <>
                    <Typography variant="h6" sx={{ mb: 2 }}>
                        Members
                    </Typography>

                    {membersLoading ? (
                        <>
                            <Skeleton />
                            <Skeleton />
                            <Skeleton />
                        </>
                    ) : members?.length === 0 ? (
                        <Typography
                            color="text.secondary"
                            sx={{ mb: 3 }}
                        >
                            No members found
                        </Typography>
                    ) : (
                        (members || []).map((member: MailingListMember) => (
                            <Box
                                key={member.email}
                                sx={{
                                    display: "flex",
                                    justifyContent: "space-between",
                                    alignItems: "center",
                                    borderBottom: "1px solid",
                                    borderColor: "divider",
                                    py: 1.5,
                                }}
                            >
                                <Box>
                                    <Typography>
                                        {member.email}
                                    </Typography>

                                    {member.member_id === null && (
                                        <Typography
                                            variant="caption"
                                            color="text.secondary"
                                        >
                                            External email
                                        </Typography>
                                    )}
                                </Box>

                                <Button
                                    color="error"
                                    disabled={updating}
                                    onClick={() =>
                                        handleKickMember(member.email)
                                    }
                                >
                                    Kick
                                </Button>
                            </Box>
                        ))
                    )}

                    <Typography
                        variant="h6"
                        sx={{ mt: 4, mb: 2}}
                    >
                        Add email
                    </Typography>

                    <Box
                        sx={{
                            display:"flex",
                            gap:2,
                        }}
                    >
                        <TextField
                            fullWidth
                            type="email"
                            label="Email Address"
                            value={email}
                            onChange={(event) =>
                                setEmail(event.target.value)
                            }
                            onKeyDown={(event) => {
                                if(event.key === "Enter") {
                                    handleAddMember();
                                }
                            }}
                        />

                        <Button
                            variant="contained"
                            disabled={
                                updating || !email.trim()
                            }
                            onClick={handleAddMember}
                        >
                            Add
                        </Button>
                    </Box>
                </>
            )}
        </Box>
    );
}