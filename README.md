# Hands-on | Building an accessible web interface with AWS Amplify and Amazon Bedrock Flows

When you picture a generative AI application, a chat window probably comes to mind. Now think about the forms you fill out at work. Which one would be easier to complete if you could describe what happened in your own words and review a draft with the fields already filled in?

In this hands-on lab, we’ll build that interface with **AWS Amplify** and **Amazon Bedrock Flows**. You’ll use the keyboard to generate and edit a draft, then test a new intake rule with the same page still open.

**Use case: maintenance requests for a supermarket chain**

Imagine you work at one of the stores. Near the end of your shift, you write this report for the maintenance team:

> Freezer 3 started beeping again. The display has read −8 °C since 2 pm. It happened yesterday too, then stopped on its own.

From the store floor, “Freezer 3” seems specific enough. Now imagine you’re at the maintenance desk handling requests from dozens of stores. Which store should you send the technician to? And has today’s alarm stopped yet?

We’ll use those two questions to evaluate the draft. First, we’ll change the prompt and see what the model picks up. Then we’ll write a Python rule and run the same test again. The employee can edit and copy the draft before sharing it. The lab stops before anyone submits a ticket.

**Time** 40–60 minutes including cleanup · **Region** us-east-1 · **Estimated cost** US$0–1 for one short run with fictional reports and immediate cleanup

[Infrastructure](code/stack.py) · [Lab client](desk.py) · [Results](#5-compare-the-three-results) · [Cleanup](#7-clean-up-the-lab)

## Architecture

![Browser sign-in and maintenance report processing through Amplify, Cognito, API Gateway, Lambda and a Bedrock flow](images/architecture.png)

[Editable AWS diagram](images/architecture.svg) · [Diagrama e guia em português](README.pt-BR.md)

Follow the numbers from the employee’s browser. The static site is public. The operator account controls who can generate a draft.

1. **Load the form.** Amplify Hosting serves the React build and a public configuration file. The operator can open the sign-in screen without AWS credentials.
2. **Sign in.** Amplify Auth signs the operator in with Amazon Cognito. Only an administrator can create a user in this pool.
3. **Check the request.** Amplify REST sends the ID token and the report to API Gateway. The authorizer verifies the token. The request validator checks the JSON body against the [OpenAPI contract](code/api.json).
4. **Check the text.** Lambda trims the report. A string of spaces can pass a minimum-length check, but it has no usable content. Lambda rejects it before inference.
5. **Call the alias.** Lambda sends one string to the `live` alias of the Bedrock flow. The alias points to a numbered snapshot.
6. **Extract a draft.** The prompt node uses Amazon Nova Micro. The output node returns a string. Lambda checks completion, parses JSON and validates all four fields. In the last experiment it also applies the [review rule](code/review.py).
7. **Review and copy.** The response travels back through the same API. Edit the summary, confirm the store and copy the draft. No ticket database or dispatch integration is involved.

| Request | Who handles it? | What reaches the model? |
| --- | --- | --- |
| OPTIONS /tickets | API Gateway mock integration | Nothing |
| POST /tickets with a valid ID token and report | API Gateway → Lambda → Bedrock Flows | Fictional report text |
| Copy draft | Browser clipboard | Nothing |

## Hands-on lab

### 1. Check access and prepare CloudShell

#### Explore the project

📂 **amplify-bedrock-flows-lab/**<br>
├─ 📄 [`inspect.sh`](inspect.sh) — checks the region and resources<br>
├─ 📄 [`code/stack.py`](code/stack.py) — generates the template<br>
└─ 📄 [`lab.sh`](lab.sh) — deploys in stages

☁️ **What gets created** · `lab.sh` — Amplify hosts the form and Cognito handles sign-in. API Gateway and Lambda pass the report to a Bedrock Flow for a draft.

Use a sandbox AWS account, a recent browser and a billing alert. Keep real store and customer data out of the lab. Sign in to the console, select **US East (N. Virginia)** and open **CloudShell** from the top bar. Use a standard environment with a home directory. Run the shell commands from the same tab. The AWS CLI uses the current console role.

- Your role needs CloudShell, CloudFormation and permission to create and delete the resources in [the template generator](code/stack.py). Include IAM role creation and PassRole for Lambda and Bedrock, the regional REST API, Amplify manual deployments, Cognito admin operations and CloudWatch Logs. The worker invokes the flow. The model role invokes Nova Micro.
- Check that your account permits Nova Micro on demand and has room for one Amplify app, one REST API, one pool, a Lambda function and a Bedrock flow with two versions. Check [Bedrock model access](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html) and [regional support](https://docs.aws.amazon.com/bedrock/latest/userguide/models-regions.html).
- Budget assumes fewer than 30 short model calls, one small static upload, one user and cleanup within the hour in us-east-1 (December 2026). The estimate excludes unrelated traffic and taxes. The sign-in page remains public until deletion. Anyone with a valid lab account can incur model charges. Keep the password private. Review [Bedrock](https://aws.amazon.com/bedrock/pricing/), [Amplify](https://aws.amazon.com/amplify/pricing/) and [API Gateway](https://aws.amazon.com/api-gateway/pricing/) pricing. None of the commands enforces a spending cap.

Create a unique name. If you reopen CloudShell later, restore this exact value instead of generating another one.

```bash
export AWS_REGION=us-east-1 AWS_DEFAULT_REGION=us-east-1 AWS_PAGER=""
export STACK="desk-flow-$(date +%s)"
echo "$STACK"
git clone https://github.com/higorbarbosa/amplify-bedrock-flows-lab.git "$STACK"
cd "$STACK"
ls -1
```

Check that the listing includes `inspect.sh`. If it’s missing, check your directory with `pwd` before continuing.

```bash
bash inspect.sh region
```

[![CloudShell reports us-east-1, Node, Python, CLI and the Nova Micro model ID](images/region.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/region.png)

Look for `amazon.nova-micro-v1:0`. A catalog entry confirms discovery. You can still encounter an inference permission error. Use Python 3.10+, boto3 with Bedrock support, AWS CLI v2, git and Node.js 22.12+ with npm. The run pictured here used Node 24 and Python 3.13. Use the [CloudShell environment guide](https://docs.aws.amazon.com/cloudshell/latest/userguide/vm-specs.html) if your shell differs.

### 2. Deploy the stack and publish the form

Run [lab.sh](lab.sh) with experiment **1**. It builds the CloudFormation template locally, validates it, then deploys the stack. CAPABILITY_IAM acknowledges creation of the two execution roles. The first command below lets you inspect the exact JSON with `less "$STACK.json"` before running the wrapper. Press **q** to exit the viewer.

```bash
python3 code/stack.py 1 > "$STACK.json"
bash lab.sh 1
```

Open **CloudFormation → Stacks**. Select your exact stack, wait for **CREATE_COMPLETE** and choose **Outputs**. Save **Website** for later. The temporary IDs in these pictures belong to a deleted stack. Open any screenshot for its original 3,456-pixel-wide PNG. Press Back to return to the same step.

[![Stack outputs with the Website, REST endpoint, flow ID and initial version](images/outputs.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/outputs.png)

The first run creates one model snapshot. This inventory was taken after the full experiment, so it includes both numbered snapshots. Look for the pool, the API, the worker and the alias before creating the operator.

```bash
bash inspect.sh resources
```

[![CloudFormation inventory with the two IAM roles, hosting, authentication, API, worker and both snapshots](images/inventory.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/inventory.png)

In CloudShell, create one disposable operator in the lab user pool. Choose a unique password with at least 12 characters including uppercase, lowercase, a number and a symbol. Type it into the hidden prompt. The helper prints the username (**operator**). Confirm that it is enabled and marked **CONFIRMED**.

```bash
python3 desk.py user
bash inspect.sh user
```

[![Cognito confirms an administrator-created operator and disabled self-registration](images/operator.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/operator.png)

Now publish the site once. The helper runs `npm ci` and a Vite build, packages the compiled files and config.json, and sends them to the existing branch. The config holds public identifiers. See [manual Amplify deployments](https://docs.aws.amazon.com/amplify/latest/userguide/manual-deploys.html). Credentials stay out of the bundle.

```bash
python3 desk.py host
bash inspect.sh host
```

[![Amplify Hosting job 1 succeeded and the stack printed its website and API URLs](images/hosting.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/hosting.png)

Open **Website** in a separate tab. Wait for DNS and deployment propagation if necessary. Sign in with the operator account. Leave the application open for both updates.

[![Amplify sign-in screen with visible username and password labels](images/signin.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/signin.png)

### 3. Trace the request before generating a draft

What happens if someone calls the endpoint without opening your form? Use these read-only checks in CloudShell.

```bash
bash inspect.sh api
bash inspect.sh cors
```

[![API Gateway shows a Cognito authorizer, request schema, body validator and Lambda proxy](images/gateway.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/gateway.png)

Match the validator ID to **body**. Check the schema on **API Gateway → APIs → your stack → Resources → /tickets → POST → Method request**. The POST requires a report. OPTIONS lets the browser check the origin and headers before it sends the token.

[![CORS preflight lists the exact Amplify origin and the permitted headers and methods](images/cors.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/cors.png)

Open **Amazon Bedrock → Flows** in the same region. Select the stack name. Check **Prepared** and open **Edit in flow builder**. Use the node names to follow the string from the input to the prompt and on to the output.

[![Prepared flow and the Edit in flow builder control](images/flow.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/flow.png)

Paste the following fictional incident into **Test flow**. Compare the subject of yesterday’s sentence with the state of the alarm today.

```text
Freezer 3 started beeping again. The display has read −8 °C since 2 pm. It happened yesterday too, then stopped on its own.
```

[![Flow input connected to DraftTicket, then to FlowOutputNode, with the example in the test pane](images/builder.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/builder.png)

Choose **Run**. In our preview the model extracted the freezer and retained yesterday’s incident. It left both the store and the question empty. A JSON parser can accept that response even though the dispatcher still needs a location.

[![Test flow returns a JSON draft with two empty fields and the temperature in the summary](images/preview.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/preview.png)

Leave without saving edits. On **Versions**, find the first snapshot. On **Aliases**, look for **live**. The editor tests a working draft. The deployed API uses the published alias. A prompt edit in the editor alone does not move that alias. Return to the flow details using the breadcrumb if **Save and exit** is the only exit button.

[![Bedrock shows a prepared flow with version 1](images/version-one.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/version-one.png)

[![The live alias routes application traffic to version 1](images/alias.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/alias.png)

### 4. Generate and review a draft with the keyboard

Return to the site. Look at the empty review panel. A worker who cannot use the model can still choose **Fill in manually**.

[![New request with the incident report and an empty review panel](images/form.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/form.png)

Use **Tab** to reach **Generate draft** with the report empty. Press **Enter**. Focus returns to **What happened?** and the error explains what to enter.

[![The empty report has a focus outline and a text error under the controls](images/error.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/error.png)

Choose **Use example**. Read the report, including the minus sign. Yesterday’s alarm stopped. Today’s status remains unknown.

[![Example text includes the equipment number, temperature, time and previous occurrence](images/report.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/report.png)

Press **Tab** from the report, then **Enter**. The page announces progress in a status region. Moving the keyboard focus to the button should leave an orange outline.

[![The Generate draft button changes while the status region reports progress](images/loading.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/loading.png)

In this run, the model returned **Freezer 3**. Store and Follow-up question were both empty. Read the original report next to the draft. The technician would have to call back.

[![First draft with a missing store and no follow-up question](images/first-draft.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/first-draft.png)

Try **Fill in manually** before you have edits worth keeping. This clears the draft, keeps the original narrative and focuses **Store**. You can complete the form without spending tokens. Generate again only if you intend to replace the current draft.

[![Manual entry begins in the Store field and retains the report on the left](images/manual.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/manual.png)

### 5. Compare the three results

Before changing anything, keep the same four JSON keys and the same browser tab. We will change the follow-up instruction first, then enforce two checks in code.

```bash
bash lab.sh 2
bash inspect.sh versions
```

[The revised prompt](code/flow.py) asks about the current alarm as well as the store. Check **UPDATE_COMPLETE**. You should see **live** pointing to **2** and both numbered versions in **Prepared** status. [How Bedrock flow versions and aliases work](https://docs.aws.amazon.com/bedrock/latest/userguide/flows-deploy.html).

[![Alias live routes to snapshot 2. DRAFT and both numbered versions are listed](images/versions.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/versions.png)

Choose **Use example**, append ` Store 12.` and generate again. In our run the follow-up asked whether the alarm was still active. Notice the store field contained just the digits.

[![Store 12 provided in the report and a question about the current alarm](images/known-store.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/known-store.png)

Remove the store and repeat. The same alarm question came back. The model had missed the store again. This gives you a regression case you can reproduce without depending on the exact wording of a generated summary.

[![A missing store goes unmentioned by the prompt-only rule](images/alarm-only.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/alarm-only.png)

Tab to **Store** and enter `Store 12` manually. Put the cursor in **Follow-up question** and press **Tab**. Check the visible focus on **Copy draft**.

[![Store 12 entered by a reviewer and the Copy draft button focused](images/edit.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/edit.png)

Press **Enter**. The status confirms a copy. No maintenance order is submitted.

[![Confirmation that the draft was copied and no ticket submitted](images/copy.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/copy.png)

Run the third experiment. It reuses version 2 and adds [a small Python rule](code/review.py) to the Lambda package. The report supplies the store number and the explicit alarm state. The model still drafts the summary and identifies the equipment. Inspect the [tests](tests/test_desk.py) to see the exact phrases recognized.

```bash
bash lab.sh 3
bash inspect.sh release
python3 desk.py compare
```

[![The stack updated, the alias still points to flow 2 and Amplify has a single successful job](images/single-build.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/single-build.png)

Enter the lab password again. **Look at the second row.** Adding the store removes precisely one question. The last line makes the state explicit, so the operator can skip both questions.

| Text appended to the example | Store | Follow-up in this run |
| --- | --- | --- |
| Nothing | Empty | Which store is this? Is the alarm still active? |
| Store 12. | Store 12 | Is the alarm still active? |
| Store 12. The alarm is still active. | Store 12 | Empty |

[![Three signed HTTP 200 responses with two questions, one question and then an empty question field](images/cases.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/cases.png)

Repeat those edits in the same page. For this fictional example, “beeping” counts as an alarm. The rule recognizes a small English vocabulary. In particular, use the literal phrases `Store 12` and `The alarm is still active` for the controlled test. It can misread negation, conflicting store numbers or an unfamiliar phrase. A human must verify all facts. **Copy draft** copies exactly the reviewed fields.

Inspect the [React form](web/src/main.jsx) and [focus styles](web/src/style.css). Use only **Tab**, **Shift+Tab** and **Enter** to move through the form. We checked visible focus on the example, manual entry, store, equipment, summary, follow-up and copy controls. With VoiceOver or NVDA running, verify that the empty-field alert, generation status and completion are announced. We verified keyboard operation and the browser status text. Screen reader speech, zoom and contrast still require manual evaluation. See the [W3C keyboard guide](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html) and [status messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html).

Try a request outside the form to see where each failure stops. The API check signs in using Cognito and keeps the ID token in memory.

```bash
python3 desk.py check
```

[![Unauthenticated request 401, missing report 400, whitespace 400, valid report 200](images/api-checks.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/api-checks.png)

HTTP 401 comes from the authorizer. An authenticated empty object fails the Gateway schema. A whitespace-only string gets through that structural check and Lambda returns 400 before calling the flow. A valid draft returns 200. Compare [Gateway request validation](https://docs.aws.amazon.com/apigateway/latest/developerguide/api-gateway-method-request-validation.html) with the [Lambda handler](code/handler.py). Model wording varies. This exercise measures observable field behavior, not a model accuracy rate.

### 6. Troubleshoot the lab

| Symptom | What to check |
| --- | --- |
| npm ci fails | Run node -v, check disk space and the lockfile. Use Node 22.12+ or 24. |
| CloudFormation rolls back | Read the first failed logical resource under Events. For Bedrock, check region, invocation access and IAM propagation. Delete the failed stack before choosing a new name. |
| Website loads but sign-in fails | Confirm the operator belongs to the pool printed for this stack. Recheck Cognito status and the browser client. |
| Browser cannot reach the API | Compare the exact origin including https with the OPTIONS result. Use the lab’s main branch domain. |
| HTTP 502 or no draft | Inspect the Lambda log group for the exception class. Check the live alias and model permissions. Use manual entry if the model returns malformed JSON. |
| Same question after an update | Wait for UPDATE_COMPLETE, check the alias and experiment number, and regenerate the draft. Existing drafts stay editable. |
| Input is wrong but passes validation | Review the source text. A required field and a length check cannot detect a false claim or a prompt injection. |

Run the four local test groups in CloudShell. The contract test deliberately supplies invalid model output, which explains the logged ValueError entries. Look for **OK** at the end.

```bash
python3 -m unittest discover -s tests -v
```

[![Four offline test groups pass, including malformed model responses and the decision table](images/unit-tests.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/unit-tests.png)

### 7. Clean up the lab

Sign out, close the public lab website and replace any copied text with harmless content. Your CloudShell home directory persists. If you lost the variable, recover the exact stack name in CloudFormation. Check the target before typing the name at the deletion prompt.

```bash
echo "$STACK"
python3 desk.py show
bash lab.sh delete
bash inspect.sh cleanup
```

Wait for **DELETE_COMPLETE**, then look for zero matching log groups and Amplify apps. Our run shows two deleted stacks because an early template attempt rolled back. A normal run needs one. CloudFormation retains deletion history. If deletion fails, look for DELETE_FAILED in **Events**, resolve that dependency and retry deletion on the same stack.

[![Both lab attempts show DELETE_COMPLETE followed by zero remaining log groups and hosting apps](images/cleanup.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/cleanup.png)

The stack owns the user pool, hosted site, gateway, Lambda function, log group, IAM roles, flow versions and alias. CloudTrail history, aggregate metrics and any account-level invocation logging follow your account’s retention settings. Remove your disposable clone only if it contains no work you need.

```bash
test "$(pwd)" = "$HOME/$STACK" && test -d .git && cd "$HOME" && rm -rf -- "./$STACK"
unset STACK
```
