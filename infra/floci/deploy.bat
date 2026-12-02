@echo off
setlocal
set AWS_ENDPOINT_URL=http://localhost:4566
set AWS_DEFAULT_REGION=us-east-1
set AWS_ACCESS_KEY_ID=test
set AWS_SECRET_ACCESS_KEY=test

aws ecs create-cluster --cluster-name cafeteria >nul || goto :error
echo Cluster cafeteria listo

for %%s in (postgres redis api web) do (
  aws ecs register-task-definition --cli-input-json file://infra/floci/%%s-task.json >nul || goto :error
  aws ecs create-service --cluster cafeteria --service-name %%s --task-definition cafeteria-%%s --desired-count 1 >nul || goto :error
  echo Servicio %%s creado
  if "%%s"=="redis" timeout /t 10 >nul
)
echo Despliegue completo
exit /b 0

:error
echo ERROR: fallo el despliegue, revisa el mensaje de arriba
exit /b 1