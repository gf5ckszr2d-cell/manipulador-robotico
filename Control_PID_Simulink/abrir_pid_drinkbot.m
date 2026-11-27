% Abrir el modelo y ejecutar la simulacion basica.
carpeta=fileparts(mfilename('fullpath'));
cd(carpeta);
open_system(fullfile(carpeta,'DrinkBot_PID_Basico.slx'));
salida=sim('DrinkBot_PID_Basico');
open_system('DrinkBot_PID_Basico/Posicion_grados_1');
openfig(fullfile(carpeta,'respuesta_PID.fig'),'visible');
disp('Listo. En Simulink pulsa Run para repetir; los parametros estan en Model Workspace.');
