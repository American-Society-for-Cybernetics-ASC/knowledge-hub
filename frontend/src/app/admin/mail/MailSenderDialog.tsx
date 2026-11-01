"use client";
import { useAddError } from "@/components/layout/ErrorContext";
import { backendFetch } from "@/lib/api/client";
import {
  PatchMailSender,
  PostMailProvider,
  PostMailSender,
  ReadGmailAppPasswordMailProvider,
  ReadGmailOauthMailProvider,
  ReadMailProvider,
  ReadMailSender,
  TestMailProvider,
} from "@/types/mail";
import { Add, Info, Refresh } from "@mui/icons-material";
import {
  Alert,
  Button,
  Container,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControl,
  Grid,
  InputLabel,
  LinearProgress,
  Link,
  MenuItem,
  Select,
  Skeleton,
  Stack,
  TextField,
} from "@mui/material";
import { useEffect, useState } from "react";
import useSWR from "swr";

export default function MailSenderDialog({
  isOpen,
  onClose,
  sender,
  mutate,
}: {
  isOpen: boolean;
  onClose: () => void;
  sender: ReadMailSender | "new";
  mutate: () => void;
}) {
  const addError = useAddError();

  const base: Partial<ReadMailSender> = sender === "new" ? {} : sender;

  const [providerType, setProviderType] = useState<
    PostMailProvider["provider_type"]
  >(base.provider?.provider_type || "gmail_app_password");
  const [provider, setProvider] = useState<PostMailProvider | undefined>();
  const [name, setName] = useState<string | undefined>(undefined);
  const [description, setDescription] = useState<string | undefined>(undefined);

  const [testing, setTesting] = useState<boolean>(false);

  const dirty: Partial<PostMailSender> = {
    name,
    description,
    provider,
  };

  const current: Partial<PostMailSender> = {
    // I.e. once set to "", stop showing the original
    name: dirty.name !== undefined ? dirty.name : base.name,
    description: dirty.description !== undefined ? dirty.description : base.description,
    // base.provider isn't a valid PostMailProvider (sensitive fields aren't included)
    provider: dirty.provider,
  };

  const isDirty = Object.values(dirty).some((p) => p !== undefined);
  const readyToCreate = provider !== undefined && name && description;
  const readyToPatch =
    isDirty && name !== "" && description != "";

  async function handleSubmit() {
    if (sender === "new" && readyToCreate) {
      const body: PostMailSender = {
        provider,
        name,
        description,
      };
      await backendFetch("/mail/senders", {
        method: "POST",
        body: JSON.stringify(body),
      })
        .then(() => {
          onClose();
          mutate();
        })
        .catch(addError);
      return;
    }
    if (sender !== "new" && readyToPatch) {
      const body: PatchMailSender = dirty;
      await backendFetch(`/mail/senders/${base.id}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      })
        .then(() => {
          onClose();
          mutate();
        })
        .catch(addError);
    }
  }

  let form;
  switch (providerType) {
    case "gmail_app_password":
      form = (
        <GmailAppPasswordForm
          baseProvider={base.provider}
          setProvider={setProvider}
        />
      );
      break;
    case "gmail_oauth":
      form = (
        <GmailOauthForm
          baseProvider={base.provider}
          setProvider={setProvider}
        />
      );
      break;
    default:
      form = <></>;
      break;
  }

  return (
    <Dialog open={isOpen} onClose={onClose} fullWidth>
      <DialogTitle>Configure Mail Sender</DialogTitle>
      <DialogContent dividers={true}>
        {testing && provider && (
          <TestingDialog
            onClose={() => setTesting(false)}
            provider={provider}
          ></TestingDialog>
        )}
        <form id="provider-form" action={handleSubmit}>
          <Stack spacing={1}>
            <FormControl fullWidth required>
              <InputLabel id="provider-type-label">Provider</InputLabel>
              <Select
                labelId="provider-type-label"
                label="Provider"
                value={providerType}
                disabled={sender !== "new"} // Currently can't change provider type.
                onChange={(e) =>
                  setProviderType(
                    e.target.value as PostMailProvider["provider_type"],
                  )
                }
              >
                <MenuItem value={"gmail_app_password"}>
                  Gmail (via App Password)
                </MenuItem>
                <MenuItem value={"gmail_oauth"}>Gmail (via OAuth)</MenuItem>
              </Select>
            </FormControl>
            <TextField
              required
              name="name"
              type="text"
              value={current.name || ""}
              slotProps={{ htmlInput: { maxLength: 16 } }}
              onChange={(e) => setName(e.target.value)}
              label="Name"
              variant="outlined"
            />
            <TextField
              required
              name="description"
              type="text"
              fullWidth
              value={current.description || ""}
              slotProps={{ htmlInput: { maxLength: 100 } }}
              onChange={(e) => setDescription(e.target.value)}
              label="Description"
              multiline
              rows={4}
              variant="outlined"
            />
            {form}
          </Stack>
        </form>
      </DialogContent>
      <DialogActions>
        <Button variant="contained" color="error" onClick={onClose}>
          Cancel
        </Button>
        <Button
          variant="contained"
          disabled={current.provider === undefined}
          form="provider-form"
          onClick={() => setTesting(true)}
        >
          Test Provider
        </Button>
        <Button
          variant="contained"
          disabled={sender === "new" ? !readyToCreate : !readyToPatch}
          type={"submit"}
          form="provider-form"
        >
          {sender === "new" ? "Create" : "Save"}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function TestingDialog({
  onClose,
  provider,
}: {
  onClose: () => void;
  provider: PostMailProvider;
}) {
  const [email, setEmail] = useState<string | undefined>(undefined);
  const [loading, setLoading] = useState(false);
  const [testResult, setTestResult] = useState<true | string | undefined>(
    undefined,
  );

  async function handleTest() {
    if (email !== undefined) {
      setLoading(true);
      const body: TestMailProvider = {
        email,
        provider,
      };
      await backendFetch("/mail/test_provider", {
        method: "POST",
        body: JSON.stringify(body),
      })
        .then(() => {
          setTestResult(true);
        })
        .catch((e) => setTestResult(e.message));
      setLoading(false);
    }
  }

  return (
    <Dialog open={true} onClose={onClose}>
      <DialogContent>
        <Stack spacing={6}>
          {testResult === true ? (
            <Alert variant="outlined" severity="success">
              Email sent without errors. Check your inbox, accounting for
              possible delays with the service.
            </Alert>
          ) : testResult !== undefined ? (
            <Alert variant="outlined" severity="error">
              Error sending email: {testResult}
            </Alert>
          ) : loading ? (
            <LinearProgress />
          ) : (
            <></>
          )}
          <TextField
            required
            name="email"
            type="email"
            value={email || ""}
            onChange={(e) => setEmail(e.target.value)}
            label="Email"
            variant="outlined"
          />
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button variant="contained" color="error" onClick={onClose}>
          Cancel
        </Button>
        <Button
          variant="contained"
          disabled={email === undefined}
          onClick={handleTest}
        >
          Test
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function GmailAppPasswordForm({
  baseProvider,
  setProvider,
}: {
  baseProvider: ReadMailProvider | undefined;
  setProvider: (value: PostMailProvider | undefined) => void;
}) {
  const asGmailAPProvider = (
    baseProvider && baseProvider.provider_type === "gmail_app_password"
      ? baseProvider
      : {}
  ) as Partial<ReadGmailAppPasswordMailProvider>;

  const [google_username, setGoogleUsername] = useState(
    asGmailAPProvider.google_username || "",
  );
  const [app_password, setAppPassword] = useState<string | undefined>(undefined);

  useEffect(() => {
    const provider: PostMailProvider | undefined =
      (google_username &&
        app_password && {
          provider_type: "gmail_app_password",
          google_username,
          app_password,
        }) ||
      undefined;
    setProvider(provider);
  }, [google_username, app_password, setProvider]);

  return (
    <>
      <TextField
        required={baseProvider === undefined}
        name="google_username"
        type="email"
        value={google_username}
        onChange={(e) => {
            if (app_password === undefined) {
              setAppPassword("");
            }
          setGoogleUsername(e.target.value);
        }}
        label="Google Username (email)"
        variant="outlined"
      />
      <Grid container direction="row">
        <Grid size={11}>
          <TextField
            required={baseProvider === undefined}
            type="password"
            name="app_password"
            // Indicate that it is currently filled out, even though we aren't allowed to know its current value
            value={(baseProvider !== undefined && app_password === undefined) ? "___________" : app_password || ""}
            onKeyDown={() => {
              if (app_password === undefined) {
                setAppPassword("");
              }
            }}
            onChange={(e) => {
              setAppPassword(e.target.value);
            }}
            label="App Password"
            variant="outlined"
            fullWidth
          />
        </Grid>
        <Grid>
          <Link href="https://support.google.com/accounts/answer/185833">
            <Info></Info>
          </Link>
        </Grid>
      </Grid>
    </>
  );
}

function GmailOauthForm({
  baseProvider,
  setProvider,
}: {
  baseProvider: ReadMailProvider | undefined;
  setProvider: (value: PostMailProvider | undefined) => void;
}) {
  const addError = useAddError();
  const { data, mutate } = useSWR<string[]>(
    "/mail/admin/oauth_users",
    backendFetch,
    {
      onError: addError,
    },
  );

  const asGmailOauthProvider = (
    baseProvider && baseProvider.provider_type === "gmail_oauth"
      ? baseProvider
      : {}
  ) as Partial<ReadGmailOauthMailProvider>;

  const [google_username, setGoogleUsername] = useState(
    asGmailOauthProvider.google_username || "",
  );

  useEffect(() => {
    const provider: PostMailProvider | undefined =
      (google_username && {
        provider_type: "gmail_oauth",
        google_username,
      }) ||
      undefined;
    setProvider(provider);
  }, [google_username, setProvider]);

  if (!data) {
    return <Skeleton />;
  }

  return (
    <>
      <Grid container direction="row">
        <Grid size={11}>
          <FormControl fullWidth required={baseProvider === undefined}>
            <InputLabel id="gmail-username-label">User</InputLabel>
            <Select
              labelId="gmail-username-label"
              label="User"
              value={google_username}
              onChange={(e) => setGoogleUsername(e.target.value)}
            >
              {data.map((email) => (
                <MenuItem key={email} value={email}>
                  {email}
                </MenuItem>
              ))}
            </Select>
          </FormControl>
        </Grid>
        <Grid size={1}>
          <Stack>
            <Container
              style={{ alignItems: "center", justifyContent: "center" }}
            >
              <Link
                component={"a"}
                href={process.env.NEXT_PUBLIC_API_URL + "/oauth/google_begin"}
                title="Grant access to a google account"
                target="_blank"
              >
                <Add></Add>
              </Link>
            </Container>
            <Button onClick={() => mutate()} title="Check for changes to available accounts">
              <Refresh></Refresh>
            </Button>
          </Stack>
        </Grid>
      </Grid>
    </>
  );
}
