commands.txt

source <(azd env get-values | grep AZURE_ENV_NAME)
bash ./azd-hooks/deploy.sh app $AZURE_ENV_NAME