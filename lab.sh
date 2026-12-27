#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
: "${STACK:?Set STACK to desk-flow- followed by a unique timestamp}"
[[ "$STACK" =~ ^desk-flow-[0-9]+(-v)?$ ]] || { echo 'Invalid lab stack name'; exit 2; }
export AWS_DEFAULT_REGION=us-east-1 AWS_REGION=us-east-1 AWS_PAGER=""
state() {
    aws cloudformation describe-stacks --stack-name "$STACK" --query 'Stacks[0].StackStatus' --output text
}
case "${1:-}" in
  1|2|3)
    if [[ "$1" == 1 ]]; then
        exists=$(aws cloudformation list-stacks --query "StackSummaries[?StackName=='$STACK' && StackStatus!='DELETE_COMPLETE'].StackName" --output text)
        [[ -z "$exists" ]] || { echo 'That stack name already exists. Use a fresh name.'; exit 1; }
    else
        state
        python3 desk.py show
    fi
    file=$(mktemp)
    trap 'rm -f "$file"' EXIT
    python3 code/stack.py "$1" > "$file"
    aws cloudformation validate-template --template-body "file://$file" --query Capabilities
    aws cloudformation deploy --stack-name "$STACK" --template-file "$file" --capabilities CAPABILITY_IAM
    python3 desk.py show
    ;;
  delete)
    state
    read -r -p "Enter the exact stack name to delete: " name
    [[ "$name" == "$STACK" ]] || { echo 'Name did not match. Stopping.'; exit 1; }
    aws cloudformation delete-stack --stack-name "$STACK"
    aws cloudformation wait stack-delete-complete --stack-name "$STACK"
    echo "Deleted $STACK"
    ;;
  *) echo 'Choose an experiment (1, 2, 3) or delete.'; exit 2 ;;
esac
