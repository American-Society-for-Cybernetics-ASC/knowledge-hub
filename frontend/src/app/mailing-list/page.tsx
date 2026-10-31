"use client";

import {
    Box,
    Button, 
    Card,
    CardContent,
    Skeleton,
    Typography,
} from "@mui/material";

import { useContext, useState } from "react";
import useSWR from "swr";

import { AddErrorContext } from "@/components/layout/ErrorContext";
import { backendFetch } from "@/lib/api/client";

import {
    joinMailingList,
    leaveMailingList,
    MailingList,
} from "@/lib/api/mailingList";

export default function MailingListPage() {
    const addError = useContext(AddErrorContext);

    const [updatingId, setUpdatingId] = useState<number | null>(null);

    const {
        data: mailingLists,
        isLoading,
    } = useSWR<MailingList[]>("/mailing-lists/", backendFetch, {onError: addError});

    async function handleJoin(mailingListId: number) {
        setUpdatingId(mailingListId);

        try {
            await joinMailingList(mailingListId);
        } catch(error) {
            if(error instanceof Error) {
                addError(error);
            } else {
                addError("An unexpected error occurred");
            }
        } finally {
            setUpdatingId(null);
        }
    }

    async function handleLeave(mailingListId: number) {
        setUpdatingId(mailingListId);

        try {
            await leaveMailingList(mailingListId);
        } catch(error) {
            if(error instanceof Error) {
                addError(error);
            } else {
                addError("An unexpected error occurred");
            }
        } finally {
            setUpdatingId(null);
        }
    }

    return(
        <Box sx={{ p: 4, maxWidth: 800 }}>
            <Typography variant="h4" sx={{ mb: 3}}>
                Mailing Lists
            </Typography>

            {isLoading ? (
                <>
                    <Skeleton height={120} />
                    <Skeleton height={120} />
                </>
            ): mailingLists?.length === 0 ? (
                <Typography color="text.secondary">
                    No mailing lists are available.
                </Typography>
            ): (
                (mailingLists || []).map((mailingList) => (
                    <Card
                        key={mailingList.mailing_list_id}
                        sx={{ mb: 2}}
                    >
                        <CardContent>
                            <Typography variant="h6">
                                {mailingList.name}
                            </Typography>

                            {mailingList.email && (
                                <Typography
                                    variant="body2"
                                    color="text.secondary"
                                >
                                    {mailingList.email}
                                </Typography>
                            )}

                            {mailingList.description && (
                                <Typography sx={{ mt: 2, mb: 2}}>
                                    {mailingList.description}
                                </Typography>
                            )}

                            {mailingList.mailing_list_id != null && (
                                <Box sx={{ mt: 2}}>
                                    <Button
                                    variant="contained"
                                    disabled={
                                        updatingId === mailingList.mailing_list_id
                                    }
                                    onClick={() =>
                                        handleJoin(mailingList.mailing_list_id!)
                                    }
                                    >
                                        Join
                                    </Button>

                                    <Button
                                        variant="outlined"
                                        sx={{ ml: 1 }}
                                        disabled={
                                            updatingId === mailingList.mailing_list_id
                                        }

                                        onClick={() => 
                                            handleLeave(mailingList.mailing_list_id!)
                                        }
                                        >
                                            Leave
                                    </Button>
                                </Box>
                            )}
                        </CardContent>
                    </Card>
                ))
            )}
        </Box>
    );
}