import { backendFetch } from "./client";

export interface MailingList {
    mailing_list_id: number | null;
    name: string;
    description: string | null;
    email: string | null;
}

export interface MailingListMember {
    mailing_list_id: number;
    email: string;
    member_id: number | null;
}

export function getMailingLists(): Promise<MailingList[]> {
    return backendFetch<MailingList[]>("/mailing-lists/");
}

export async function joinMailingList(mailingListId: number): Promise<void> {
    await backendFetch<void>(
        `/mailing-lists/${mailingListId}/join`,
        {
            method: "POST",
        },
    );
}

export async function leaveMailingList(mailingListId: number): Promise<void> {
    await backendFetch<void>(
        `/mailing-lists/${mailingListId}/leave`,
        {
            method: "POST"
        },
    );
}

export async function getMailingListMembers(mailingListId: number): Promise<MailingListMember[]> {
    return backendFetch<MailingListMember[]>(
        `/mailing-lists/${mailingListId}/members`
    );
}

export async function addMailingListMember(mailingListId: number, email: string): Promise<void> {
    await backendFetch<void>(
        `/mailing-lists/${mailingListId}/members/add?email=${encodeURIComponent(email)}`,
        {
            method: "POST",
        },
    );
}

export async function kickMailingListMember(mailingListId: number, email: string): Promise<void> {
    await backendFetch<void>(
        `/mailing-lists/${mailingListId}/members/kick?email=${encodeURIComponent(email)}`,
        {
            method: "POST",
        },
    );
}

export async function registerMailingList(email: string): Promise<void> {
    await backendFetch<void>(
        `/mailing-lists/register?mailing_list_email=${encodeURIComponent(email)}`,
        { method: "POST" },
    );
}