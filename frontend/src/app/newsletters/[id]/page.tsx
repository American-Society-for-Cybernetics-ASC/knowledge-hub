"use client";
import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { Typography } from "@mui/material";
import { backendFetch } from "@/lib/api/client";

interface Newsletter {
    id: number;
    name: string;
    content: string;
    published_at: string;
}

export default function NewsletterDetailPage() {
    const { id } = useParams();
    const router = useRouter();
    const [newsletter, setNewsletter] = useState<Newsletter | null>(null);
    const [error, setError] = useState(false);

    useEffect(() => {
        backendFetch<Newsletter>(`/newsletters/${id}`)
            .then(setNewsletter)
            .catch(() => setError(true));
    }, [id]);

    if (error) {
        return (
            <div className="max-w-3xl p-4">
                <Typography variant="body1">Newsletter not found.</Typography>
            </div>
        );
    }

    if (!newsletter) {
        return (
            <div className="max-w-3xl p-4">
                <Typography variant="body1">Loading...</Typography>
            </div>
        );
    }

    return (
        <div className="max-w-3xl p-4">
            <button
                onClick={() => router.push("/newsletters")}
                className="text-sm text-blue-600 hover:underline mb-4 block"
            >
                ← Back to newsletters
            </button>
            <Typography variant="h5" className="mb-4">
                {newsletter.name}
            </Typography>
            <Typography variant="body2" className="text-gray-500 mb-4">
                {new Date(newsletter.published_at).toLocaleDateString()}
            </Typography>
            <StaticRenderer content={newsletter.content} />
        </div>
    );
}

function StaticRenderer({ content }: { content: string }) {
    return (
        <div>
            {content.split("\n").map((line, i) => {
                if (line.startsWith("# "))
                    return <Typography key={i} variant="h4" sx={{ mt: 1 }}>{line.slice(2)}</Typography>;
                if (line.startsWith("## "))
                    return <Typography key={i} variant="h5" sx={{ mt: 1 }}>{line.slice(3)}</Typography>;
                if (line.startsWith("### "))
                    return <Typography key={i} variant="h6" sx={{ mt: 1 }}>{line.slice(4)}</Typography>;
                const parts = line.split(/(\*\*[^*]+\*\*|\*[^*]+\*)/g);
                const rendered = parts.map((part, j) => {
                    if (part.startsWith("**") && part.endsWith("**"))
                        return <strong key={j}>{part.slice(2, -2)}</strong>;
                    if (part.startsWith("*") && part.endsWith("*"))
                        return <em key={j}>{part.slice(1, -1)}</em>;
                    return part;
                });
                return <Typography key={i} variant="body1">{rendered}</Typography>;
            })}
        </div>
    );
}