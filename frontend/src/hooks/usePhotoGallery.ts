import { Camera, CameraResultType, CameraSource, Photo } from '@capacitor/camera';

export const takePicture = async () => {
  try {
      const photo = await Camera.getPhoto({
        resultType: CameraResultType.Uri,
        source: CameraSource.Camera,
        quality: 100,
      });
      return {
        photo,
      };
  } catch (error) {
    console.error('Error taking picture:', error);
    throw error; 
  }
};
