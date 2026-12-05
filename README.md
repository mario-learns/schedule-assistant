# Family Texting Assistant
A serverless AI assistant that a family reaches by plain text message. Text it like you'd text a person, and it turns the request into real actions. Powered by Amazon's Nova 2 on Amazon Bedrock and the whole system deploys into one AWS account with a single command.

## Features

- **Natural-language events.** "Christmas part at the in-laws on 12/25 @ 6pm" becomes an event on a shared Google Calendar, and everyone gets a text.
- **"What's coming up?"**
- **Scheduled reminders** 
- **Confirm before acting.** Nothing is created or sent to anyone until the sender replies **YES**
- **Family-only.** Numbers MUST be allow-listed
- **Infrastructure as code.** Every AWS resource is defined in `template.yaml`.
