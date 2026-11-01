"use client";

import { useEffect, useState } from "react";
import { Button, Grid, Typography } from "@mui/material";
import StaticContent from "@/components/StaticContent";
import { getCurrentUser } from "@/lib/api/me";

interface NavItem {
  label: string;
  href: string;
}

export default function Home() {
  const [isAdminOrMod, setIsAdminOrMod] = useState(false);

  useEffect(() => {
    getCurrentUser()
      .then((user) => {
        setIsAdminOrMod(
          user.tier === "administrator" ||
            user.tier === "manager" ||
            user.tier === "moderator",
        );
      })
      .catch(() => {});
  }, []);

  const navItems: NavItem[] = [
    { label: "Groups", href: "/groups" },
    { label: "Membership", href: "/membership" },
    { label: "Notifications", href: "/notifications" },
    ...(isAdminOrMod ? [{ label: "Admin", href: "/admin" }] : []),
  ];

  return (
    <div>
      <header>
        <Typography variant="h4">Welcome to the Knowledge Hub</Typography>
        <StaticContent
          slug="home"
          default="Jump to a section below to get started."
        />
      </header>

      <Grid container spacing={2} sx={{ mt: 2 }}>
        {navItems.map((item, i) => (
          <Button
            key={`nav-button-${i}`}
            variant="contained"
            href={item.href}
            sx={{ py: 1.5 }}
          >
            {item.label}
          </Button>
        ))}
      </Grid>
    </div>
  );
}