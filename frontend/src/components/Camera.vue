<template>
  <ion-content>
    <ion-fab vertical="bottom" horizontal="center" slot="fixed">
      <ion-fab-button @click="capturePhoto">
        <ion-icon name="camera"></ion-icon>
      </ion-fab-button>
    </ion-fab>
  </ion-content>
</template>

<script setup>
import { takePicture } from '../hooks/usePhotoGallery.ts';

const capturePhoto = async () => {
  try {
    const imageUrl = await takePicture();
    console.log('Image URL:', imageUrl);
  } catch (error) {
    console.error('Error capturing photo:', error);
  }
};
</script>

<style scoped>
ion-fab-button {
  background-color: #4caf50;
  color: #fff;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.2);
  width: 60px;
  height: 60px;
  border-radius: 50%;
  font-size: 24px;
}

ion-fab-button:hover {
  background-color: #45a049;
}

ion-fab-button:active {
  box-shadow: none;
}
</style>
