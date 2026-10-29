export interface FailedEmail {
  id: number;
  last_sent: string;
  retries: number;
  error?: string;
  email: {
    sender: string;
    recipients: string[];
    subject: string;
  };
}

export interface PostGmailAppPasswordMailProvider {
  provider_type: "gmail_app_password";
  google_username: string;
  app_password: string;
}
export type ReadGmailAppPasswordMailProvider = Omit<
  PostGmailAppPasswordMailProvider,
  "app_password"
>;

export interface PostGmailOauthMailProvider {
  provider_type: "gmail_oauth";
  google_username: string;
}
export type ReadGmailOauthMailProvider = PostGmailOauthMailProvider;

export type PostMailProvider =
  PostGmailAppPasswordMailProvider | PostGmailOauthMailProvider;
export type ReadMailProvider =
  ReadGmailAppPasswordMailProvider | ReadGmailOauthMailProvider;
export type PatchMailProvider = Partial<PostMailProvider>;

interface MailSender<T> {
  id: string;
  name: string;
  description: string;
  provider: T;
}

export type ReadMailSender = MailSender<ReadMailProvider>;
export type PatchMailSender = Partial<
  Omit<MailSender<PatchMailProvider>, "id">
>;
export type PostMailSender = Omit<MailSender<PostMailProvider>, "id">;

export interface TestMailProvider {
  provider: PostMailProvider;
  email: string;
}
