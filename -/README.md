# Family Texting Assistant
A serverless AI assistant that a family reaches by plain text message. Text it like you'd text a person, and it turns the request into real actions. Powered by Claude on Amazon Bedrock and the whole system deploys into one AWS account with a single command.

## Features

- **Natural-language events.** "Christmas part at the in-laws on 12/25 @ 6pm" becomes an event on a shared Google Calendar, and everyone gets a text.
- **"What's coming up?"**
- **Scheduled reminders** 
- **Confirm before acting.** Nothing is created or sent to anyone until the sender replies **YES**
- **Family-only.** Numbers MUST be allow-listed
- **Infrastructure as code.** Every AWS resource is defined in `template.yaml`.

## Setup

### 1. Google Calendar (one time, in the [Google Cloud console](https://console.cloud.google.com))

No Google key is downloaded or stored. Google trusts the Lambda's AWS role instead (Workload Identity Federation).

1. **Create a project.** Note its **project number** (Dashboard → Project info).
2. **Enable the API.** APIs & Services → Library → *Google Calendar API* → Enable.
3. **Create a service account.** IAM & Admin → Service Accounts → Create, name it `family-calendar`. Skip the role and key steps. Note its email.
4. **Create the pool.** IAM & Admin → Workload Identity Federation → Create pool. Pool ID `family-assistant`.
5. **Add the AWS provider** to that pool. Provider type *AWS*, provider ID `aws`, enter your 12-digit **AWS account ID**. Keep the default attribute mapping.
6. **Let the Lambda use the service account.** On the pool page → Grant access → *Grant access using service account impersonation* → pick `family-calendar`, attribute `aws_role`, value:
   `arn:aws:sts::<AWS account ID>:assumed-role/<stack name>-assistant`
   (This gives it the *Workload Identity User* role.) Skip the config download; the code builds it.
7. **Share the calendar.** In Google Calendar → the family calendar's Settings → Share with specific people → add the service account email with *Make changes to events*. Copy the **Calendar ID** from the same page.

### 2. Deploy

1. Copy `samconfig.example.toml` to `samconfig.toml` and fill in your values, including `GoogleProjectNumber` and `GoogleServiceAccountEmail`. `capabilities` must be `CAPABILITY_NAMED_IAM`.
2. Run `sam build` then `sam deploy`.
3. Point your phone number's two-way SMS at the `InboundSmsTopicArn` output and add family members with `scripts/add_member.sh`.
